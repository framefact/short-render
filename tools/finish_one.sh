#!/bin/bash
cd /downloads/video-pipeline || exit 1
S="${1:-st18}"
.venv/bin/python run.py --config "configs/$S.json" --steps tts,clean,timing,captions
.venv/bin/python tools/render_chunks.py --config "configs/$S.json" --chunk 40
.venv/bin/python run.py --config "configs/$S.json" --steps sound,mux,cover,qc
.venv/bin/python tools/framesheet.py --config "configs/$S.json"
echo "== ${S} DONE"
