#!/usr/bin/env python3
"""Render one frame range of a short to its own segment file.

A 4K pass is minutes of work on a small box, so the render is cut into ranges
that each fit inside one command; the segments are concatenated afterwards.

    python tools/chunk_render.py configs/gh_drowning.json build/drowning/timing.json \
        build/drowning/seg_00.mp4 0 140
"""
import json
import sys

from pipeline import config, render


def main(argv):
    cfg_path, timing_path, out, start, end = argv[1:6]
    cfg = config.load(cfg_path)
    with open(timing_path, encoding="utf-8") as fh:
        timing = json.load(fh)
    render.render(cfg, timing, out, int(start), int(end), crf=18)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
