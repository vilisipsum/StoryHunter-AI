# StoryHunter Studio — v5
A local-first web application for human editors and AI agents. Includes a responsive dark dashboard, source discovery, SQLite story library, background jobs, research and writing agents, editable scene scripts, approval gates and narrated MP4 exports.

## Run on macOS / Linux
Install Python 3.10+, FFmpeg, eSpeak and DejaVu Sans fonts. macOS: `brew install python ffmpeg espeak` and install DejaVu Sans fonts. Ubuntu: `sudo apt-get install python3-venv ffmpeg espeak fonts-dejavu-core`. Windows: use WSL Ubuntu.

```sh
git clone https://github.com/vilisipsum/StoryHunter-AI.git
cd StoryHunter-AI
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```
Visit http://127.0.0.1:8000 and enter the access token printed in the terminal. No API key is needed for the seeded original-fiction demo or local renderer. Open Story studio, select The Library of Tomorrow, review its draft, approve and render. Follow Agent activity, then download the MP4.

## Enable AI research and writing
Before running the server, export your API key and optionally select a compatible Responses API model. API charges apply; never commit credentials.
```sh
export OPENAI_API_KEY='your-key'
export OPENAI_MODEL='gpt-5-mini'
python app.py
```
The AI uses web search for a research dossier and a second call to create structured scenes and publishing metadata. Outputs need human review. Discovery is live via Hacker News and optional worksafe 4chan catalog metadata with explicit terms confirmation. Reddit and other restricted sources are authorized JSON imports only.

## Agent API
All /api endpoints require Authorization: Bearer YOUR_LOCAL_TOKEN. Write requests use JSON. The same API backs the UI, so agents and people share one workspace.
- GET /api/state — stories, settings, jobs.
- POST /api/discover — {"source":"hn","limit":10}; 4chan: {"source":"chan","board":"sci","limit":10,"confirmed":true}.
- POST /api/import — {"authorized":true,"leads":[{"title":"Lead","source":"Reddit import","url":"https://example.org/story","metrics":{"upvotes":100}}]}.
- POST /api/stories/ID/research — {}.
- POST /api/stories/ID/draft — {"seconds":60}.
- PUT /api/stories/ID/draft — {"draft":{...},"revision":CURRENT_REVISION}.
- POST /api/stories/ID/approve — {"confirmed":true,"revision":CURRENT_REVISION}. Human editorial action only.
- POST /api/stories/ID/render — {}.
- GET /api/stories/ID/video — download approved render.
Jobs return job_id; poll /api/state. Editing or researching invalidates approval and previous video. Example client: `curl -H "Authorization: Bearer $STORYHUNTER_TOKEN" http://127.0.0.1:8000/api/state`.

## Security / scope
Single trusted local user or cooperating agent. Server binds to localhost; token protects API. Do not expose to the public internet without HTTPS, real user authentication, per-user permissions, quotas and storage isolation. Data lives in ignored instance/; no source bodies, user handles, or secrets committed. Do not collect or adapt material without permission. Anonymous stories are leads, not facts. The renderer uses original graphic scenes, captions and synthetic speech, not cinematic generated footage. No YouTube auto-upload. Engagement signal is a heuristic, not a virality probability.
Background jobs run in one server process; interrupted jobs fail on restart. Output duration is approximate. Live source access and AI API compatibility depend on configuration and network connectivity.

## Test
```sh
python -m unittest discover -s tests -v
```


## Free narration: Voice Studio (v3.1)
The existing eSpeak engine is free and local. For natural neural narration, install the optional Kokoro-82M dependency inside the same virtual environment:

```sh
# macOS: Homebrew eSpeak NG (needed for some phonemizers)
brew install espeak-ng
# Ubuntu: sudo apt-get install espeak-ng
source .venv/bin/activate
bash scripts/setup_voices.sh
python app.py
```

Use Python 3.11 or 3.12 for broad dependency compatibility. The first Kokoro synthesis downloads model and voice assets from Hugging Face; storage, CPU and network resources are your own. No paid TTS API or API key. Once assets and language dependencies are cached, synthesis runs locally. The setup command installs the English pronunciation model and verifies real narration before you launch the app. For Hindi/Hinglish, run bash scripts/setup_voices.sh --hindi to verify the Hindi model as well. Rerun it in the same virtual environment if the model setup is incomplete. Neural voice package availability is not proof that model assets are cached or that phonemization works on a given machine.

In Story studio, select a narrator, set 0.70–1.30x speed, enter preview text and generate a WAV preview. Save the draft, review and approve it, then render a video using the saved voice and speed. With Kokoro installed, new drafts without a selected voice default to Adam. Saved narrator choices and approved legacy drafts keep their original voice. Without Kokoro, new drafts default to eSpeak US. If a selected neural voice fails, the app never silently substitutes a basic voice. After updating, install the updated requirements.txt in the app environment so Devanagari shaping works even without Pillow Raqm. New Hindi and Hinglish drafts use a Hindi narrator unless you choose another voice. With Kokoro set up this is a neural voice; use **Spoken text override** to give the Hindi narrator Devanagari phonetics while keeping Latin Hinglish captions. Audition mixed-language lines before publishing. The bundled OFL Noto Sans Devanagari font is used for Devanagari captions in both renderers.

### Agent voice API
- GET /api/voices — voice IDs, engines, language and local package availability.
- POST /api/voices/preview — JSON {"voice":"kokoro:am_adam","speed":0.9,"text":"The story begins at midnight."}; returns audio/wav.
- PUT /api/stories/ID/draft — include voice and speed in the complete draft, with the current revision, then obtain human approval and render as before.

### Third-party licenses
- Kokoro model and voice weights: https://huggingface.co/hexgrad/Kokoro-82M (Apache-2.0); voice catalogue https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md.
- Kokoro Python code: https://github.com/hexgrad/kokoro. See upstream licenses for code and transitive dependencies.
- eSpeak NG: https://github.com/espeak-ng/espeak-ng (GPL-3.0-or-later).
Models and external executables are installed separately, not committed to this repository. Retain notices if redistributing dependencies or weights. Review source-story and platform rights separately from TTS licensing.


## v4: Discovery intelligence and editorial autopilot
- Existing URLs now refresh engagement metrics. Observations are retained (up to 100 per story), and two scans at least 60 seconds apart enable a raw interactions/hour delta. This is not a calibrated cross-platform viral score.
- Discovery autopilot optionally scans Hacker News and selects 1–3 undrafted leads by engagement. It runs research, writing and independent critique. Each lead can cost up to three model calls; web-search fees may apply. It does not approve, render or publish automatically.
- Select documentary, mystery, human drama, horror/suspense or science; English, Hindi or Hinglish; and 30/60/90/120/180-second target scripts. Actual duration depends on narration.
- Manual research notes and editorial checks permit an offline editing workflow. AI critique is advisory, not verified fact-checking.
- Approved new renders include a scene-level SRT based on measured encoded segment durations, an original first-scene cover, MP4, story metadata, research and critique in a ZIP. Older renders may lack sidecars. The current graphics renderer is still not a cinematic visual generation engine.
- Editor and agent tokens are different. Only editor token can approve. Agents can prepare drafts and render already-approved drafts. Keep editor token out of automated clients. Existing single-user localhost trust model remains; do not expose publicly.

### New API
- POST /api/pipeline: {"count":1,"seconds":60,"style":"mystery","language":"en","scan":true,"confirmed":true}
- POST /api/stories/ID/pipeline: {"seconds":60,"style":"documentary","language":"en","confirmed":true,"critique":true}
- POST /api/stories/ID/critique: {}
- PUT /api/stories/ID/research: {"research":"Your source notes","revision":CURRENT_REVISION}
- GET /api/stories/ID/package: approved production ZIP.
- /api/state returns settings.role (editor/agent), editorial checks and momentum where available.
Set STORYHUNTER_AGENT_TOKEN if you need a stable agent credential. If unset, a separate random token is printed on start. Source observations and new columns migrate on startup; back up instance/ before upgrading.


## v5: MoneyPrinterTurbo Visual Studio
Pins MIT-licensed MoneyPrinterTurbo as a Git submodule (not a copied fork), with an isolated local worker and one StoryHunter UI. Upstream: https://github.com/harry0703/MoneyPrinterTurbo/tree/7f2ab08431a6c2c867852418a40554f37c1830f5. License retained in the submodule; upstream repository unchanged.

### Setup (macOS/Linux)
Use Python 3.11, Git and FFmpeg/FFprobe with the `subtitles` (libass) filter on the app's PATH. Check with `ffmpeg -hide_banner -filters | grep subtitles`. On macOS, if Homebrew's regular FFmpeg lacks the filter, use `brew install ffmpeg-full` and `export PATH="$(brew --prefix ffmpeg-full)/bin:$PATH"` before starting the app. Separate environments keep MoneyPrinterTurbo dependencies isolated.
```sh
git pull origin main
bash scripts/setup_mpt.sh
source .venv/bin/activate
export STORYHUNTER_PEXELS_KEY='your-key'   # or STORYHUNTER_PIXABAY_KEY
export OPENAI_API_KEY='your-key'           # optional vision review; research also uses it
python app.py
```
Pexels/Pixabay stock APIs require credentials and compliance with quotas and media terms. Local Kokoro/eSpeak has no per-character TTS fee. Vision requests can incur charges. Paid video-generation providers and upstream cross-posting are disabled in this integration. Stock montage is not AI-generated footage. Windows users can use WSL.

### Workflow
Save a script with short stock search terms for each scene. Select provider and confirm external use, then render and review. The engine cuts one stock clip per scene to the measured narration timeline and saves the actual asset ID, source page, applicable provider-policy reference and edit range for footage used. This is a rights-review trail, not proof of clearance. If no attributable clip covers a scene, broaden its search term or shorten it. StoryHunter burns in timed captions and checks decoding, both stream lengths, portrait ratio and silent narration. The optional visual editor samples the opening, scene boundaries and midpoints, not full motion or audio. If that AI check fails, the playable preview survives and the check can be retried without rendering. An editor still reviews facts, rights and visuals/audio and approves the saved draft before delivering the exact preview; mechanical defects block delivery, and other warnings require explicit human override. The ZIP includes the MP4, storyboard, subtitles, review and asset manifest. Old preview files remain on disk after edits; manage storage manually.

### Agent API
- GET /api/stories/ID/storyboard
- POST /api/stories/ID/cinema: {"source":"pexels","vision":true,"confirmed":true,"revision":CURRENT_REVISION}
- GET /api/stories/ID/cinema/PREVIEW_ID/video: private current-revision preview.
- POST /api/stories/ID/cinema/PREVIEW_ID/ai-review: {"confirmed":true,"revision":CURRENT_REVISION} runs or retries AI review on the same MP4.
- POST /api/stories/ID/cinema/PREVIEW_ID/apply-suggestions: {"confirmed":true,"revision":CURRENT_REVISION}
- POST /api/stories/ID/cinema/PREVIEW_ID/deliver: editor only, {"confirmed":true,"revision":CURRENT_REVISION,"override":false}
- GET /api/state: current preview and review. Agent can repeat render and revisions with explicit authorization, but not deliver.
Not an autonomous publisher or continuous video-understanding engine. Live provider access, upstream install and vision API require real credentials and end-to-end testing.
