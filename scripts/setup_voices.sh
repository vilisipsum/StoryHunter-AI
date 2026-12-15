#!/usr/bin/env bash
# Install and validate the optional local neural narrator in StoryHunter's venv.
set -euo pipefail
if [[ $# -gt 1 || (${1:-} != "" && ${1:-} != --hindi) ]]; then
  printf '%s\n' 'Usage: bash scripts/setup_voices.sh [--hindi]' >&2
  exit 2
fi
cd "$(dirname "$0")/.."
python_bin="${STORYHUNTER_PYTHON:-${VIRTUAL_ENV:-$PWD/.venv}/bin/python}"
if [[ ! -x "$python_bin" ]]; then
  printf '%s\n' 'Create and activate the StoryHunter Python 3.11 or 3.12 virtual environment first.' >&2
  exit 1
fi
"$python_bin" -m pip install -r requirements-voices.txt
if ! "$python_bin" -c 'import en_core_web_sm' >/dev/null 2>&1; then
  "$python_bin" -m spacy download en_core_web_sm
fi
"$python_bin" - "${1:-}" <<'PY'
import sys
import tempfile
from pathlib import Path
from voices import HINDI_NEURAL_VOICE, NEURAL_VOICE, synthesize

with tempfile.TemporaryDirectory() as tmp:
    synthesize('The first chapter begins.', Path(tmp) / 'narration.wav', NEURAL_VOICE)
    if sys.argv[1] == '--hindi':
        synthesize('पहला अध्याय शुरू होता है।', Path(tmp) / 'hindi.wav', HINDI_NEURAL_VOICE)
        print('Kokoro Hindi verified with Alpha.')
print('Kokoro English verified with Adam. Restart StoryHunter to load the voice defaults.')
PY
