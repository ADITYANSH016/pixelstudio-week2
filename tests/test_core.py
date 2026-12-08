from io import BytesIO
from types import SimpleNamespace as NS
import pytest
from PIL import Image
from storage import Library, normalize_image
from prompts import edit_prompt, search_prompt
from ai import Gemini, local_search, validate_ids


def picture(color):
    stream = BytesIO()
    Image.new('RGB',(32,24),color).save(stream,'PNG')
    return stream.getvalue()


def test_version_history_and_branch(tmp_path):
    db=Library(tmp_path/'lib.sqlite3')
    i=db.add('beach.png',picture('red'),'Sunny beach')
    v1=db.active(i)['id']
    v2=db.add_edit(i,v1,picture('blue'),'Make blue','Blue ocean','test-model')
    assert db.active(i)['id']==v2
    db.revert(i,v1)
    assert db.active(i)['id']==v1
    v3=db.add_edit(i,v1,picture('green'),'Make green','Green forest','test-model')
    assert [v['number'] for v in db.versions(i)]==[3,2,1]
    assert db.active(i)['parent']==v1
    assert db.active(i)['id']==v3
    assert Library(tmp_path/'lib.sqlite3').active(i)['caption']=='Green forest'
    with pytest.raises(ValueError): db.revert(i,'not-valid')
    db.delete(i)
    assert not db.cards() and not db.versions(i)


def test_search_and_prompt():
    cards=[{'image_id':'a','name':'trip.png','caption':'Sunny beach and ocean'},{'image_id':'b','name':'park.png','caption':'Green forest'}]
    assert local_search('show me the ones with a beach',cards)==['a']
    assert validate_ids(['a','unknown','a','b'],cards)==['a','b']
    assert 'Sunny beach' in search_prompt('ocean',cards)
    assert 'Preserve' in edit_prompt('Add a tree') or 'preserve' in edit_prompt('Add a tree')
    with pytest.raises(ValueError): edit_prompt(' ')


def test_invalid_upload():
    with pytest.raises(Exception): normalize_image(b'not an image')


def test_adapter_extracts_image_and_errors_without_image():
    g=Gemini.__new__(Gemini)
    g.edit_model='mock-model'
    g.types=NS(GenerateContentConfig=lambda **kwargs:kwargs)
    g.part=lambda data:data
    returned=picture('blue')
    response=NS(candidates=[NS(content=NS(parts=[NS(inline_data=NS(data=returned,mime_type='image/png'))]))])
    calls=[]
    def generate(**kwargs):
        calls.append(kwargs)
        return response
    g.client=NS(models=NS(generate_content=generate))
    assert g.edit(picture('red'),'Make blue')==normalize_image(returned)
    assert calls[0]['config']['response_modalities']==['TEXT','IMAGE']
    response.candidates=[]
    with pytest.raises(RuntimeError): g.edit(picture('red'),'Make blue')
