#!/usr/bin/env python3
"""Render one frame range of a short, so several runners can work in parallel.

Every range renders the same frames it would render in a single pass: the frame
index is global, the scene is looked up from the timing file, and the encoder
settings come from the config. The segments therefore concatenate with a stream
copy and no seam.

    python tools/render_range.py --config configs/st18.json --start 0 --end 45 --out seg_000.mp4
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pipeline import config as cfgmod  # noqa: E402
from pipeline import render as rendermod  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--start", type=int, required=True)
    ap.add_argument("--end", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--timing", help="timing.json (defaults to the build dir)")
    a = ap.parse_args()

    cfg = cfgmod.load(a.config)
    p = cfgmod.paths(cfg)
    timing_path = a.timing or p["timing"]
    timing = json.load(open(timing_path, encoding="utf-8"))
    total = int(round(timing["total"] * cfg["fps"]))
    start = max(0, a.start)
    end = min(a.end, total)
    if start >= end:
        raise SystemExit(f"empty range {start}-{end} of {total}")
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    rendermod.render(cfg, timing, a.out, start=start, end=end)
    print(f"[range] frames {start}-{end} of {total} -> {a.out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
