#!/usr/bin/env python3
"""Render one config in memory-bounded chunks, then stitch the segments.

The 4K flat engine peaks near 1.2 GB of RSS on a 2 GB box, so a single
long-running frame loop gets OOM-killed. Each chunk runs in its own process,
which returns every byte to the OS, and the segments are joined with a stream
copy so nothing is re-encoded.
"""
import argparse
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pipeline import config as cfgmod  # noqa: E402
from pipeline import render as rendermod  # noqa: E402


def one_chunk(cfg_path, timing_path, out, start, end):
    cfg = cfgmod.load(cfg_path)
    timing = json.load(open(timing_path, encoding="utf-8"))
    rendermod.render(cfg, timing, out, start=start, end=end)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--chunk", type=int, default=40)
    ap.add_argument("--chunk-index", type=int)
    ap.add_argument("--start", type=int)
    ap.add_argument("--end", type=int)
    ap.add_argument("--out")
    args = ap.parse_args()

    cfg = cfgmod.load(args.config)
    p = cfgmod.paths(cfg)
    timing = json.load(open(p["timing"], encoding="utf-8"))
    total_frames = int(round(timing["total"] * cfg["fps"]))

    if args.chunk_index is not None:
        s = args.chunk_index * args.chunk
        e = min(s + args.chunk, total_frames)
        one_chunk(args.config, p["timing"], args.out, s, e)
        return 0

    seg_dir = os.path.join(cfg["build"], "segments")
    os.makedirs(seg_dir, exist_ok=True)
    segs = []
    for i, s in enumerate(range(0, total_frames, args.chunk)):
        e = min(s + args.chunk, total_frames)
        seg = os.path.join(seg_dir, f"seg_{i:03d}.mp4")
        segs.append(seg)
        if os.path.exists(seg) and os.path.getsize(seg) > 10000:
            print(f"[chunk {i}] cached {s}-{e}", flush=True)
            continue
        print(f"[chunk {i}] frames {s}-{e} of {total_frames}", flush=True)
        subprocess.run([sys.executable, os.path.abspath(__file__),
                        "--config", args.config, "--chunk-index", str(i),
                        "--chunk", str(args.chunk), "--out", seg], check=True)

    listing = os.path.join(seg_dir, "list.txt")
    with open(listing, "w", encoding="utf-8") as f:
        for seg in segs:
            f.write(f"file '{seg}'\n")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
                    "-i", listing, "-c", "copy", p["video"]], check=True)
    print(f"[render] {total_frames} frames -> {p['video']}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
