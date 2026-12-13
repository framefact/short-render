#!/usr/bin/env python3
"""Turn a beats file into a render matrix: one job per beat-range."""
import argparse
import json
import math


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", required=True)
    ap.add_argument("--ranges", type=int, default=4)
    a = ap.parse_args()
    data = json.load(open(a.file, encoding="utf-8"))
    jobs, beats = [], []
    for bi, b in enumerate(data["beats"]):
        beats.append({"name": b["name"], "line": b["line"]})
        step = math.ceil(b["frames"] / a.ranges)
        for r in range(a.ranges):
            s = r * step + 1
            e = min(s + step - 1, b["frames"])
            if s > b["frames"]:
                continue
            jobs.append({"beat": b["name"], "script": "beat_scene.py",
                         "object": b["object"], "args": b.get("args", ""),
                         "frames": b["frames"], "start": s, "end": e,
                         "idx": f"{bi}_{r}"})
    print("matrix=" + json.dumps(jobs))
    print("beats=" + json.dumps(beats, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
