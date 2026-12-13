#!/usr/bin/env python3
"""Four frames from a finished short, one per beat, as a single sheet."""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image  # noqa: E402
from pipeline import config as cfgmod  # noqa: E402
from pipeline import render as rendermod  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    a = ap.parse_args()
    cfg = cfgmod.load(a.config)
    p = cfgmod.paths(cfg)
    timing = json.load(open(p["timing"], encoding="utf-8"))
    total = timing["total"]
    scenes = timing["scenes"]
    backdrop = rendermod.Backdrop(cfg)
    fonts = rendermod.Fonts(cfg)
    ims = []
    for i, sc in enumerate(scenes):
        nxt = scenes[i + 1]["start"] if i + 1 < len(scenes) else total
        dur = nxt - sc["start"]
        csc = cfg["scenes"][i] if i < len(cfg["scenes"]) else {}
        for key in ("diagram", "motion", "crop_bias"):
            if csc.get(key) is not None:
                sc[key] = csc[key]
        if csc.get("fill") is not None:
            sc["fill"] = csc["fill"]
        img = rendermod.scene_image(cfg, backdrop, fonts, sc, dur * 0.55, dur, i)
        ims.append(img.convert("RGB"))
    w = ims[0].width // 4
    h = ims[0].height // 4
    sheet = Image.new("RGB", (w * len(ims), h), "white")
    for i, im in enumerate(ims):
        sheet.paste(im.resize((w, h)), (i * w, 0))
    out = f"/downloads/sheet_{cfg['slug']}.png"
    sheet.save(out)
    print(f"[framesheet] {out} {sheet.size}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
