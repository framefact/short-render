#!/usr/bin/env python3
"""Render a short's beats locally, resumably, one chunk at a time.

Blender writes numbered PNGs, so a stretch that dies leaves the frames it
finished. This driver looks for the first missing frame in a beat and starts
there, which means any stretch can pick up exactly where the last one stopped.

    python3 tools/local_render.py --file beats/st18.json --res 1080x1920 --samples 4
"""
import argparse
import json
import os
import subprocess
import sys

BLENDER = "/downloads/blender/blender-4.2.3-linux-x64/blender"
SCRIPT = "tools/blender/beat_scene.py"


def frames_done(d, total):
    n = 0
    for i in range(1, total + 1):
        if os.path.exists(os.path.join(d, f"f_{i:04d}.png")):
            n += 1
        else:
            break
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", required=True)
    ap.add_argument("--res", default="1080x1920")
    ap.add_argument("--samples", type=int, default=4)
    ap.add_argument("--chunk", type=int, default=40)
    ap.add_argument("--out", default="build/local")
    a = ap.parse_args()

    data = json.load(open(a.file, encoding="utf-8"))
    beats = data["beats"]
    total_all = sum(b["frames"] for b in beats)
    done_all = 0
    for b in beats:
        d = os.path.join(a.out, b["name"])
        os.makedirs(d, exist_ok=True)
        total = b["frames"]
        while True:
            done = frames_done(d, total)
            if done >= total:
                break
            start = done + 1
            end = min(start + a.chunk - 1, total)
            cmd = [BLENDER, "-b", "-P", SCRIPT, "--",
                   "--object", b["object"], "--out", d,
                   "--frames", str(total), "--start", str(start),
                   "--end", str(end), "--res", a.res,
                   "--samples", str(a.samples), "--haze", "0"]
            print(f"[{b['name']}] frames {start}-{end} of {total}", flush=True)
            subprocess.run(cmd, check=True)
            new_done = frames_done(d, total)
            if new_done <= done:
                print(f"[{b['name']}] stalled at {done}", flush=True)
                return 1
        done_all += total
        pct = 100.0 * done_all / total_all
        print(f"== {b['name']} done, {done_all}/{total_all} frames, {pct:.1f}%", flush=True)
    print("ALL BEATS RENDERED", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
