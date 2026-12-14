# StoryHunter Studio — v3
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
