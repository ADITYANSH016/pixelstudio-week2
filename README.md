# PixelStudio — AI-powered image editing platform

**Week 2: AI Image Editing & Version History** | Python · Streamlit · Gemini · SQLite

PixelStudio is an AI-first image library and editor. It sends the selected image and a tailored editing instruction to a native Gemini image-generation model, displays the returned pixels, and stores the edited output as a new version. No local image-generation model, fine-tuning, or simulated edits are used.

## Quick start (Windows / VS Code)

Unzip the project, open its folder in VS Code, then run in PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

If PowerShell blocks activation, run `.venv\Scripts\python.exe -m pip install -r requirements.txt` and `.venv\Scripts\python.exe -m streamlit run app.py` instead.

On macOS/Linux, activate with `source .venv/bin/activate`. Open the local URL printed by Streamlit (normally http://localhost:8501).

Get your own key at https://aistudio.google.com/apikey and enter it in the sidebar password field. Alternatively set `GEMINI_API_KEY` as an environment variable or copy `.streamlit/secrets.example.toml` to `.streamlit/secrets.toml` and enter your key. Never commit that file. Image generation may require billing or quota; hosting the Streamlit interface for free does not make Gemini requests free. No API key is bundled.

## Demo walkthrough

1. Add two or more images you own using **Upload images**; enable automatic captions.
2. Search `show me the ones with a beach` (choose appropriate test photos). Gemini ranks captions semantically; the app explicitly labels its keyword fallback when AI search is unavailable.
3. Open a photo. Select **Add a tree** or enter `Replace the background with a sunset beach while preserving the subject`.
4. Click **Generate edit**. The real API returns image bytes. The UI shows a before/current comparison and saves version 2 only after receiving a valid image.
5. Edit again to create version 3, then revert to version 1. Verify version 2 and 3 thumbnails remain accessible. Edit from V1 to create V4 with V1 as its parent.
6. Download the edited PNG. Test a deliberately incorrect model ID: the edit must fail without adding a version.

## Architecture

```text
Streamlit UI (app.py)
  |-- upload / detail / history / download
  |-- prompt presets + tailored templates (prompts.py)
  |-- Gemini adapter (ai.py)
  |     |-- image + caption prompt -> vision model -> description
  |     |-- image + edit prompt -> image model -> actual image bytes
  |     `-- query + captions -> vision/text model -> ranked image IDs
  `-- SQLite storage (storage.py)
        |-- images: name, active version
        `-- versions: PNG bytes, parent, number, caption, UTC time, prompt, model
```

### API selection and prompt engineering

- `gemini-2.5-flash-image` is the configurable default for generative editing (Nano Banana). Native image generation is required: a caption-only vision LLM cannot return edited pixels. `response_modalities=['TEXT','IMAGE']` requests image output; the adapter inspects candidate parts for an inline image, validates it, and rejects text-only output. Model availability can change; set the model fields to compatible IDs available on your Gemini account.
- `gemini-2.5-flash` is the configurable caption and search default. Captions describe visible objects, setting, lighting and composition, not guessed identity or unseen facts. Search asks for a JSON list of existing image IDs and discards invalid IDs. The caption index is inexpensive and easy to inspect; it can miss fine detail, and batch rankings are not globally calibrated.
- Edit prompts explicitly name the input as the source image, request one output image, constrain changes to the user's instruction, and ask the model to preserve unrelated subjects, proportions, composition and natural lighting. Presets turn broad actions into specific instructions. These constraints guide the model but do not guarantee pixel-perfect identity, geometry or transparency. Background removal preset intentionally produces a solid white background.
- The image and prompt go directly to a generative API in a single edit request. Optional re-captioning is a separate call. API latency is visible through a spinner; the visual result appears once the API finishes, not as a live pixel stream. No fabricated successful result is displayed on failure.

### Version tracking and storage

Images are normalized to PNG (maximum 2048 pixels on the longest edge), and very large uploads are rejected. Each edit gets an immutable image payload with a parent ID and increasing version number; changing the active version does not delete history. Captions can be corrected independently. SQLite transactions protect edit creation and the active pointer. The original is the normalized upload, not necessarily the original file bytes. Thumbnails are generated for display.

By default the application uses a separate temporary SQLite workspace for each Streamlit session, so visitors to a public demo do not see one another's library. This is not durable across new sessions or host restarts. Download important versions. For persistent single-user local use, set `PIXELSTUDIO_DATA_DIR` before starting:

```powershell
$env:PIXELSTUDIO_DATA_DIR = "$PWD\data"
python -m streamlit run app.py
```

Do not set a shared persistent directory on a public multi-user deployment without implementing authentication and per-user authorization. Production improvements include authenticated cloud storage, retention/cleanup for temporary workspaces, rate limits and budget caps. Uploaded content is sent to Gemini only when AI operations are requested; review the provider's privacy terms and do not upload confidential images without permission.

## Deploy on Streamlit Community Cloud

1. Create a GitHub repository and upload this folder's contents (including `.streamlit/config.toml` and `requirements.txt`, excluding keys and databases).
2. Visit https://share.streamlit.io/, sign in, create an app, choose your repository/branch and `app.py` as the main file.
3. Optionally add `GEMINI_API_KEY` under Advanced settings > Secrets for a private demo. For a public demo it is safer to let each visitor enter their own key to avoid uncontrolled API spend.
4. Deploy and copy your actual app URL into your submission. This package has not been pushed to GitHub or deployed; there is no fabricated live URL.

## Tests and grading evidence

```bash
python -m pip install pytest
python -m pytest -q
```

Four offline tests cover storage/revert/branching/deletion, prompts and search validation, invalid image uploads, and mocked image-response extraction. The mock is a unit test only, not a simulated editing mode in the app. Live API and browser tests require your environment and API key. Before submission, record the actual API result, version history before/after revert, library search, and deployment URL.

| Rubric | Implementation | Evidence to capture |
|---|---|---|
| Editing functionality | Actual Gemini image output, preset/custom prompt, visual comparison | Before/after screenshot |
| Version history | Thumbnail cards, timestamps, parent tracking, nondestructive revert | V1–V3 and restored V1 screenshots |
| Prompt engineering | Separate templates for captioning, editing and semantic search | `prompts.py`, explanation, example output |

## References

- Google Gemini image editing: https://docs.cloud.google.com/gemini/platform/models/capabilities/gemini-edit-images
- Google Gen AI SDK: https://googleapis.github.io/python-genai/
- Streamlit deployment: https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy
- Streamlit secrets: https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management
