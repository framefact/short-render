#!/usr/bin/env python3
"""Run the short pipeline: config in, mp4 out.

    python run.py --config configs/example_sunset.json
    python run.py --config configs/example_sunset.json --steps tts,timing
    python run.py --config configs/example_sunset.json --only render,mux

Steps: tts clean timing captions render sound mux cover qc
"""
import argparse
import json
import os
import sys
import time

from pipeline import (audio_clean, captions, config as cfgmod, cover, mux, qc,
                      render, sound, timing as timing_mod, tts)

STEPS = ["tts", "clean", "timing", "captions", "render", "sound", "mux",
         "cover", "qc"]
NEEDS_TIMING = {"captions", "render", "sound"}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True, help="path to the short's config json")
    ap.add_argument("--steps", default="all",
                    help="comma list of steps, or 'all' (default)")
    ap.add_argument("--skip", default="", help="comma list of steps to leave out")
    ap.add_argument("--force", action="store_true", help="redo cached tts takes")
    ap.add_argument("--timing-source", choices=["auto", "tts", "asr", "whisperx"],
                    help="override the config's timing source")
    ap.add_argument("--print-config", action="store_true")
    args = ap.parse_args(argv)

    cfg = cfgmod.load(args.config)
    if args.timing_source:
        cfg["timing"]["source"] = args.timing_source
    if args.print_config:
        print(json.dumps({k: v for k, v in cfg.items() if not k.startswith("_")},
                         ensure_ascii=False, indent=1))
        return 0

    chosen = STEPS if args.steps == "all" else [s.strip() for s in args.steps.split(",")]
    skip = {s.strip() for s in args.skip.split(",") if s.strip()}
    chosen = [s for s in chosen if s not in skip]
    unknown = [s for s in chosen if s not in STEPS]
    if unknown:
        raise SystemExit(f"unknown steps: {unknown} (known: {STEPS})")

    os.makedirs(cfg["build"], exist_ok=True)
    print(f"== {cfg['slug']}: {len(cfg['scenes'])} scenes -> {cfg['build']}")
    timings = {}
    data = None

    def timing_data():
        nonlocal data
        if data is None:
            if not os.path.exists(cfgmod.paths(cfg)["timing"]):
                raise SystemExit("timing.json missing - run the timing step first")
            data = json.load(open(cfgmod.paths(cfg)["timing"], encoding="utf-8"))
        return data

    for step in chosen:
        t0 = time.time()
        if step == "tts":
            tts.run(cfg, force=args.force)
        elif step == "clean":
            audio_clean.run(cfg)
        elif step == "timing":
            data = timing_mod.run(cfg)
        elif step == "captions":
            captions.run(cfg, timing_data())
        elif step == "render":
            render.run(cfg, timing_data())
        elif step == "sound":
            sound.run(cfg, timing_data())
        elif step == "mux":
            p = cfgmod.paths(cfg)
            mux.run(cfg, p["video"], p["mix"], p["out"])
        elif step == "cover":
            if (cfg.get("cover") or {}).get("enabled", True):
                cover.run(cfg)
        elif step == "qc":
            qc.run(cfg, cfgmod.paths(cfg)["out"])
        dt = time.time() - t0
        timings[step] = round(dt, 1)
        print(f"[{step}] {dt:.1f}s")

    report = os.path.join(cfg["build"], "stage_timings.json")
    json.dump(timings, open(report, "w", encoding="utf-8"), indent=1)
    if timings:
        print("== stage times: " + ", ".join(f"{k} {v}s" for k, v in timings.items()))
        print(f"== total {sum(timings.values()):.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
