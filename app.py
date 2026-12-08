"""PixelStudio — Streamlit frontend for the Week 2 MVP."""
import os
import tempfile
from pathlib import Path
import streamlit as st
from ai import Gemini, DEFAULT_EDIT, DEFAULT_VISION, local_search
from prompts import PRESETS
from storage import Library, normalize_image, thumbnail

st.set_page_config(page_title='PixelStudio | AI image editor', page_icon='✦', layout='wide')
st.markdown('''<style>
.block-container {max-width: 1250px; padding-top: 2rem; padding-bottom: 3rem;}
[data-testid="stSidebar"] {border-right: 1px solid rgba(128,128,128,.2);}
.stButton button {border-radius: 9px;}
[data-testid="stImage"] img {border-radius: 10px;}
</style>''', unsafe_allow_html=True)


def setting(key, default=''):
    try:
        return os.getenv(key) or st.secrets.get(key, default)
    except Exception:
        return os.getenv(key) or default


if 'workspace' not in st.session_state:
    # A public demo should not expose one visitor's images to another.
    configured = os.getenv('PIXELSTUDIO_DATA_DIR')
    st.session_state.workspace = str(Path(configured).resolve()) if configured else tempfile.mkdtemp(prefix='pixelstudio-')
if 'selected' not in st.session_state:
    st.session_state.selected = None
lib = Library(Path(st.session_state.workspace) / 'library.sqlite3')

with st.sidebar:
    st.title('✦ PixelStudio')
    st.caption('AI IMAGE WORKSPACE / WEEK 02')
    if st.button('▦  Image library', use_container_width=True):
        st.session_state.selected = None
        st.rerun()
    st.divider()
    st.subheader('AI connection')
    api_key = st.text_input('Gemini API key', type='password', placeholder='Enter your key', help='Used for Gemini requests; never stored in the image database.') or setting('GEMINI_API_KEY')
    edit_model = st.text_input('Image edit model', value=setting('GEMINI_EDIT_MODEL', DEFAULT_EDIT))
    vision_model = st.text_input('Vision / search model', value=setting('GEMINI_VISION_MODEL', DEFAULT_VISION))
    st.caption('Key configured' if api_key else 'No key configured — library and keyword search still work.')
    st.link_button('Get a Gemini API key', 'https://aistudio.google.com/apikey')
    st.divider()
    st.caption('Images are sent to Gemini only for AI operations. Model access, quotas and fees depend on your API account. Use images you have permission to edit.')
    st.caption('Local persistent workspace' if os.getenv('PIXELSTUDIO_DATA_DIR') else 'Isolated session workspace; download edits before closing.')


def ai():
    if not api_key:
        raise ValueError('Configure a Gemini API key in the sidebar.')
    return Gemini(api_key, edit_model.strip(), vision_model.strip())


def safe_error(exc):
    return str(exc).replace(api_key, '[redacted]') if api_key else str(exc)


def notice():
    if 'notice' in st.session_state:
        st.success(st.session_state.pop('notice'))


notice()
current = lib.active(st.session_state.selected) if st.session_state.selected else None
if current is None:
    st.session_state.selected = None
    st.title('Your image library')
    st.write('Upload, discover and transform your visual collection with natural language.')
    cards = lib.cards()
    a,b,c = st.columns(3)
    a.metric('Images', len(cards))
    b.metric('Saved versions', sum(len(lib.versions(x['image_id'])) for x in cards))
    c.metric('Captioned images', sum(bool(x['caption']) for x in cards))
    with st.expander('＋ Upload images', expanded=not cards):
        uploads = st.file_uploader('PNG, JPG or WebP · maximum 15 MB each', type=['png','jpg','jpeg','webp'], accept_multiple_files=True)
        auto_caption = st.checkbox('Generate AI captions on upload', value=True, disabled=not bool(api_key))
        if st.button('Add to library', type='primary', disabled=not uploads):
            count = 0
            for upload in uploads:
                try:
                    data = normalize_image(upload.getvalue())
                    caption = ''
                    if api_key and auto_caption:
                        try:
                            with st.spinner(f'Analyzing {upload.name}...'):
                                caption = ai().caption(data)
                        except Exception as exc:
                            st.warning(f'Caption unavailable for {upload.name}: {safe_error(exc)}. Image saved without a caption.')
                    lib.add(upload.name, data, caption)
                    count += 1
                except Exception as exc:
                    st.error(f'{upload.name}: {safe_error(exc)}')
            if count:
                st.success(f'Added {count} image(s).')
            cards = lib.cards()
    with st.form('search'):
        query = st.text_input('Search your collection', placeholder='e.g. show me the ones with a beach', max_chars=500)
        semantic = st.checkbox('Use Gemini semantic search', value=bool(api_key), disabled=not bool(api_key))
        submitted = st.form_submit_button('Search', use_container_width=True)
    # Save the query result across reruns; refresh when active captions or versions change.
    fingerprint = tuple((x['image_id'],x['id'],x['caption'],x['name']) for x in cards)
    cache_key = (query, semantic, fingerprint, vision_model, bool(api_key))
    if query.strip():
        if submitted or st.session_state.get('search_key') != cache_key:
            try:
                with st.spinner('Searching image captions...'):
                    ids = ai().search(query, cards) if semantic and api_key else local_search(query, cards)
                mode = 'AI semantic search' if semantic and api_key else 'Caption keyword search'
            except Exception as exc:
                ids, mode = local_search(query,cards), 'Keyword fallback — AI search unavailable'
                st.warning(safe_error(exc))
            st.session_state.search_ids, st.session_state.search_mode, st.session_state.search_key = ids, mode, cache_key
        by_id = {x['image_id']:x for x in cards}
        cards = [by_id[i] for i in st.session_state.search_ids if i in by_id]
        st.caption(f'{st.session_state.search_mode} · {len(cards)} matching image(s)')
    if not cards:
        st.info('No images match this view. Upload images, add captions, or try a different query.')
    for start in range(0,len(cards),3):
        for col,item in zip(st.columns(3),cards[start:start+3]):
            with col, st.container(border=True):
                st.image(thumbnail(item['png']), use_container_width=True)
                st.markdown(f"**{item['name'].replace('*','')}**")
                st.caption(f"Version {item['number']} · {item['caption'][:180] or 'Not captioned yet'}")
                if st.button('Open editor', key='open_'+item['image_id'], use_container_width=True):
                    st.session_state.selected = item['image_id']
                    st.rerun()
else:
    image_id = current['image_id']
    versions = lib.versions(image_id)
    by_id = {v['id']:v for v in versions}
    original = versions[-1]
    st.caption('LIBRARY / IMAGE EDITOR')
    st.title(current['name'])
    st.caption(f"Active version {current['number']} · {len(versions)} total · {current['model']}")
    left,right = st.columns([1.7,1])
    with left:
        compare = st.radio('Compare with', ['Original', 'Parent version'], horizontal=True, key='compare_'+image_id)
        before = by_id.get(current['parent'],original) if compare=='Parent version' else original
        x,y = st.columns(2)
        with x:
            st.caption(f"BEFORE · V{before['number']}")
            st.image(before['png'], use_container_width=True)
        with y:
            st.caption(f"CURRENT · V{current['number']}")
            st.image(current['png'], use_container_width=True)
        st.download_button('Download current image (PNG)', current['png'], file_name=f"pixelstudio-v{current['number']}.png", mime='image/png', use_container_width=True)
    with right:
        st.subheader('Edit with AI')
        preset = st.selectbox('Quick edit presets', list(PRESETS), key='preset_'+image_id)
        command = st.text_area('Edit instruction', value=PRESETS[preset], max_chars=2000, height=140, key=f'cmd_{image_id}_{preset}', placeholder='Replace the background with a sunset beach...')
        auto_recaption = st.checkbox('Caption the edited result', value=True)
        if st.button('✦ Generate edit', type='primary', use_container_width=True, disabled=not bool(api_key and command.strip())):
            try:
                with st.spinner('Gemini is generating the edited image...'):
                    service = ai()
                    edited = service.edit(current['png'],command)
                    caption = ''
                    if auto_recaption:
                        try:
                            caption = service.caption(edited)
                        except Exception:
                            pass  # Successful edit is retained even if captioning fails.
                    lib.add_edit(image_id,current['id'],edited,command,caption,service.edit_model)
                st.session_state.notice = 'AI edit saved as a new version.' + (' Caption unavailable; add one below.' if not caption else '')
                st.rerun()
            except Exception as exc:
                st.error('Edit failed; history unchanged. '+safe_error(exc))
        if not api_key:
            st.info('Enter a Gemini key to enable real image generation.')
        with st.expander('Search caption', expanded=not current['caption']):
            caption = st.text_area('Describe this version', value=current['caption'], max_chars=1500, key='caption_'+current['id'])
            if st.button('Save caption', key='save_caption_'+current['id']):
                lib.set_caption(current['id'],caption.strip())
                st.session_state.notice='Caption saved.'
                st.rerun()
            if st.button('Generate AI caption', disabled=not bool(api_key), key='gen_caption_'+current['id']):
                try:
                    with st.spinner('Analyzing image...'):
                        lib.set_caption(current['id'],ai().caption(current['png']))
                    st.session_state.pop('caption_'+current['id'],None)
                    st.session_state.notice='AI caption generated.'
                    st.rerun()
                except Exception as exc:
                    st.error(safe_error(exc))
    st.divider()
    st.subheader('Version history')
    st.caption('Revert to any saved version. New edits branch from the active version; previous images remain intact. Times are UTC.')
    for start in range(0,len(versions),4):
        for col,v in zip(st.columns(4),versions[start:start+4]):
            with col, st.container(border=True):
                st.image(thumbnail(v['png']), use_container_width=True)
                st.markdown(f"**V{v['number']}**"+(' · Active' if v['id']==current['id'] else ''))
                st.caption(v['created'].replace('T',' ').replace('+00:00',' UTC'))
                st.caption('Original' if not v['parent'] else f"From V{by_id[v['parent']]['number']} · {v['model']}")
                st.text(v['prompt'][:130])
                if st.button('Revert to this version',key='revert_'+v['id'],disabled=v['id']==current['id'],use_container_width=True):
                    lib.revert(image_id,v['id'])
                    st.session_state.notice=f"Restored V{v['number']}; all versions preserved."
                    st.rerun()
                st.download_button('Download',v['png'],file_name=f"pixelstudio-v{v['number']}.png",mime='image/png',key='download_'+v['id'],use_container_width=True)
    with st.expander('Manage image'):
        confirmed=st.checkbox('Permanently delete this image and all versions', key='confirm_'+image_id)
        if st.button('Delete image',disabled=not confirmed):
            lib.delete(image_id)
            st.session_state.selected=None
            st.rerun()
