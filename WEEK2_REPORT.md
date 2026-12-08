# Week 2 — AI Image Editing & Version History

## Objective
Build a natural-language image editing interface with real generative output and nondestructive version history. PixelStudio uses Python, Streamlit, Gemini APIs and SQLite. The implementation also includes a caption-based image library and semantic search.

## Editing workflow
The user uploads an image, selects it in the library and enters an editing instruction or chooses a preset. The application passes the current image and an expanded prompt to a native Gemini image model. It requests an image response and checks for valid image bytes. Successful results appear beside the original or the previous version and are stored with their associated prompt and metadata. If a request fails or returns only text, the application reports the error and keeps the current version unchanged.

## API selection
The default editing model is Gemini 2.5 Flash Image, a native multimodal generation model. A separately configurable Gemini Flash model handles visual descriptions and semantic ranking. This separation is intentional: an image-understanding model alone is not sufficient for generative editing. The API key is entered through a password widget or supplied via environment variables or Streamlit secrets; it is not included in the source code.

## Prompt engineering
The editing template asks for a single edited image, constrains changes to the requested elements and instructs the model to preserve unrelated visual content, lighting, proportions and composition. Presets expand broad user commands into specific operations. For example, the Add a tree preset asks for a realistic tree in the background matching the original perspective and lighting. The captioning template requests observable attributes and avoids inferred personal details. The search template uses the captions as a text index, returning only matching image identifiers in JSON. Invalid IDs are discarded. The model's output is not guaranteed to preserve every visual detail; the comparison view allows the user to inspect it.

## Version history
Every image has an original normalized upload and a sequence of version records. Each edit stores its own image bytes, prompt, caption, UTC timestamp, model and parent version. Revert updates the active version without deleting later edits. A new edit after a revert branches from the restored version. The interface shows thumbnail cards and the active version, as well as download buttons.

## Validation and limitations
Offline automated tests cover version history, revert and branching, caption search, prompt generation, upload validation and mocked API image-response parsing. These tests do not establish that a real Gemini request has succeeded. Live image quality, API credentials, quota, latency and deployment must be verified separately. Default session storage is isolated and temporary; optional persistent SQLite storage is intended for a single local user. Production deployment needs authenticated user accounts, durable storage, budget controls and cleanup policies.

## Submission evidence to add after running
- Actual before/after screenshot from a successful Gemini edit.
- Version history screenshot with multiple versions and a restored original.
- Screenshot of natural-language search results.
- GitHub repository URL and actual deployed Streamlit URL.

API documentation: https://docs.cloud.google.com/gemini/platform/models/capabilities/gemini-edit-images
