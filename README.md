# StoryHunter AI — scraper, research agent and video renderer

Runnable Python starter for internet story discovery, human-reviewed AI storytelling and narrated 9:16 video. See `SKILL.md` for the editorial skill and `references/` for role contracts. The demo story is original fiction.

## Quickstart (macOS / Linux)
Install Python 3.10+, FFmpeg, eSpeak and DejaVu Sans fonts (Ubuntu: `sudo apt-get install ffmpeg espeak fonts-dejavu-core`; macOS: `brew install ffmpeg espeak`, install DejaVu Sans separately). Windows: WSL Ubuntu. Font lookup depends on system font installation.

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m unittest discover -s tests -v
python scripts/render.py assets/demo-story.json --output output/story.mp4
```

## Live discovery and research
```sh
mkdir -p output
python scripts/collect.py --hn --limit 15 --output output/leads.json
# Optional: only after reviewing 4chan API terms and permitted use:
python scripts/collect.py --4chan sci his --confirm-4chan-terms --output output/chan.json
# Authorized Reddit or other data: --import-json FILE (see references/discovery.md).
# Set OPENAI_API_KEY locally (never commit it); optionally set OPENAI_MODEL.
python scripts/agent.py output/leads.json --output output/research
```
The AI makes two sequential calls (research with bounded web search, then writing). Requires API credits and compatible model; live API and collection were not tested in the build environment. `rank.py` computes scores for editorially rated inputs; the research agent selects qualitatively rather than automatically applying numeric scores. Human review required. Copy approved narration and headlines into JSON following `assets/demo-story.json`; set `approved: true` only after checking facts, safety and rights. The renderer produces static graphic scenes with captions and synthetic speech, not cinematic AI footage. No automatic YouTube upload.

## GitHub
Create a private repository (recommended for working data), then push the entire folder including `.github/`. Manual workflow dispatch renders the demo. To enable daily Hacker News discovery at 00:30 UTC / 06:00 IST, set repo variable `ENABLE_LIVE_DISCOVERY=true` in a private repo. No Reddit or 4chan jobs scheduled. Artifacts retained for seven days. To run the paid AI research job manually, set the repository secret `OPENAI_API_KEY` and choose `research` in the workflow (private repo and live discovery variable required). The AI research job is not scheduled. Do not publish restricted or private data.

```sh
git init -b main
git add .
git commit -m "Initial StoryHunter AI"
gh auth login
gh repo create storyhunter-ai --private --source=. --remote=origin --push
```
In GitHub open Actions → StoryHunter → Run workflow → demo. Download `storyhunter-output` from the run summary. Schedule requires Actions enabled and workflow on default branch. GitHub CLI must be installed separately.

## Rights and safety
No unrestricted scraping, credential bypass, private data harvesting, automatic publication or copied Reddit narration. Check source terms, rights and deletion obligations. Anonymous reports are leads, not verified facts. Review outputs. The approval flag is an editorial convention, not a security boundary.
