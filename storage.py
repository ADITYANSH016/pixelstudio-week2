"""Immutable image versions in SQLite; each version stores its own caption."""
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from io import BytesIO
from PIL import Image, ImageOps

MAX_BYTES = 15 * 1024 * 1024
MAX_PIXELS = 30_000_000


def normalize_image(data: bytes) -> bytes:
    if len(data) > MAX_BYTES:
        raise ValueError('Image exceeds 15 MB.')
    with Image.open(BytesIO(data)) as source:
        if source.width * source.height > MAX_PIXELS:
            raise ValueError('Image exceeds 30 megapixels.')
        im = ImageOps.exif_transpose(source).convert('RGBA' if 'A' in source.getbands() or 'transparency' in source.info else 'RGB')
        im.thumbnail((2048, 2048))
        output = BytesIO()
        im.save(output, format='PNG')
        return output.getvalue()


def thumbnail(data: bytes, size=(420, 280)) -> bytes:
    with Image.open(BytesIO(data)) as im:
        im.thumbnail(size)
        out = BytesIO()
        im.save(out, 'PNG')
        return out.getvalue()


class Library:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript('''CREATE TABLE IF NOT EXISTS images (
                id TEXT PRIMARY KEY, name TEXT NOT NULL, active TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS versions (
                id TEXT PRIMARY KEY, image_id TEXT NOT NULL REFERENCES images(id) ON DELETE CASCADE,
                parent TEXT, number INTEGER NOT NULL, created TEXT NOT NULL, prompt TEXT NOT NULL,
                caption TEXT NOT NULL, png BLOB NOT NULL, model TEXT NOT NULL,
                UNIQUE(image_id, number));''')

    def connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        return db

    def add(self, name, data, caption):
        png = normalize_image(data)
        image_id, vid = uuid.uuid4().hex, uuid.uuid4().hex
        with self.connect() as db:
            db.execute('INSERT INTO images VALUES (?,?,?)', (image_id, Path(name).name, vid))
            db.execute('INSERT INTO versions VALUES (?,?,?,?,?,?,?,?,?)', (vid,image_id,None,1,now(),'Original upload',caption,png,'original'))
        return image_id

    def cards(self):
        with self.connect() as db:
            return [dict(r) for r in db.execute('''SELECT i.id AS image_id, i.name, v.* FROM images i JOIN versions v ON v.id=i.active ORDER BY v.created DESC''')]

    def versions(self, image_id):
        with self.connect() as db:
            return [dict(r) for r in db.execute('SELECT * FROM versions WHERE image_id=? ORDER BY number DESC',(image_id,))]

    def active(self, image_id):
        with self.connect() as db:
            row = db.execute('SELECT v.*, i.name FROM images i JOIN versions v ON v.id=i.active WHERE i.id=?',(image_id,)).fetchone()
            return dict(row) if row else None

    def add_edit(self, image_id, parent, data, prompt, caption, model):
        png = normalize_image(data)
        vid = uuid.uuid4().hex
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if not db.execute('SELECT 1 FROM versions WHERE id=? AND image_id=?',(parent,image_id)).fetchone():
                raise ValueError('Invalid parent version.')
            number = db.execute('SELECT MAX(number)+1 FROM versions WHERE image_id=?',(image_id,)).fetchone()[0]
            db.execute('INSERT INTO versions VALUES (?,?,?,?,?,?,?,?,?)',(vid,image_id,parent,number,now(),prompt,caption,png,model))
            db.execute('UPDATE images SET active=? WHERE id=?',(vid,image_id))
        return vid

    def revert(self, image_id, version_id):
        with self.connect() as db:
            if not db.execute('SELECT 1 FROM versions WHERE id=? AND image_id=?',(version_id,image_id)).fetchone():
                raise ValueError('Version does not belong to this image.')
            db.execute('UPDATE images SET active=? WHERE id=?',(version_id,image_id))

    def set_caption(self, version_id, caption):
        with self.connect() as db:
            db.execute('UPDATE versions SET caption=? WHERE id=?',(caption,version_id))

    def delete(self, image_id):
        with self.connect() as db:
            db.execute('DELETE FROM images WHERE id=?',(image_id,))


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')
