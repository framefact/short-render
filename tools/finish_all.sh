#!/bin/bash
cd /downloads/video-pipeline || exit 1
while pgrep -f "render_chunks.py --config configs/st18.json" > /dev/null; do sleep 10; done
.venv/bin/python run.py --config configs/st18.json --steps sound,mux,cover,qc
.venv/bin/python tools/framesheet.py --config configs/st18.json
echo "== ST18 DONE"
for s in st19 st20; do
  .venv/bin/python run.py --config configs/$s.json --steps tts,clean,timing,captions
  .venv/bin/python tools/render_chunks.py --config configs/$s.json --chunk 40
  .venv/bin/python run.py --config configs/$s.json --steps sound,mux,cover,qc
  .venv/bin/python tools/framesheet.py --config configs/$s.json
  echo "== ${s} DONE"
done
echo "== CHAIN DONE"
