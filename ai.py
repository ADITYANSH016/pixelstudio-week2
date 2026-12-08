"""Google Gen AI adapter. No local generative model or simulated image edits."""
import json
import re
from prompts import CAPTION_PROMPT, edit_prompt, search_prompt
from storage import normalize_image

DEFAULT_EDIT = 'gemini-2.5-flash-image'
DEFAULT_VISION = 'gemini-2.5-flash'


class Gemini:
    def __init__(self, key, edit_model=DEFAULT_EDIT, vision_model=DEFAULT_VISION):
        from google import genai
        from google.genai import types
        self.client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=120000))
        self.types = types
        self.edit_model, self.vision_model = edit_model, vision_model

    def part(self, data):
        return self.types.Part.from_bytes(data=data, mime_type='image/png')

    def caption(self, data):
        response = self.client.models.generate_content(model=self.vision_model,
            contents=[CAPTION_PROMPT, self.part(data)])
        caption = (response.text or '').strip()
        if not caption:
            raise RuntimeError('The vision model returned no caption.')
        return caption[:1500]

    def edit(self, data, command):
        response = self.client.models.generate_content(model=self.edit_model,
            contents=[self.part(data), edit_prompt(command)],
            config=self.types.GenerateContentConfig(response_modalities=['TEXT', 'IMAGE']))
        for candidate in response.candidates or []:
            for part in getattr(candidate.content, 'parts', None) or []:
                blob = getattr(part, 'inline_data', None)
                if blob and blob.data and (blob.mime_type or '').startswith('image/'):
                    return normalize_image(blob.data)
        raise RuntimeError('The model returned no image. Check model access, safety filters and request wording.')

    def search(self, query, cards):
        if not cards:
            return []
        # Bound context size; combine ranking per batch for larger collections.
        ids = []
        for start in range(0, len(cards), 50):
            batch = cards[start:start+50]
            response = self.client.models.generate_content(model=self.vision_model,
                contents=search_prompt(query, batch),
                config=self.types.GenerateContentConfig(response_mime_type='application/json'))
            ids.extend(validate_ids(json.loads(response.text or '[]'), batch))
        return ids


def validate_ids(value, cards):
    if not isinstance(value, list):
        raise ValueError('Search response was not a JSON array.')
    allowed = {c['image_id'] for c in cards}
    return list(dict.fromkeys(x for x in value if isinstance(x,str) and x in allowed))


def local_search(query, cards):
    """Caption keyword fallback; not represented as semantic AI search."""
    stop = {'show','me','the','ones','with','a','an','of','in','find','images','pictures','photos','and','that','have','has','please','is','are','some'}
    terms = set(re.findall(r'\w+',query.lower())) - stop
    scored = []
    for c in cards:
        words = set(re.findall(r'\w+', (c['name']+' '+c['caption']).lower()))
        score = len(terms & words)
        if score:
            scored.append((score,c['image_id']))
    return [i for _,i in sorted(scored,key=lambda pair: -pair[0])]
