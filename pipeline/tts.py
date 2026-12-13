"""Step 1 - script to voice with edge-tts.

One mp3 per scene, plus the word-boundary events edge-tts returns. Those
boundaries are the cheapest accurate word timings available: they come from
the synthesiser, not from speech recognition, so they match the script text
exactly.
"""
import asyncio
import json
import os
import subprocess

import edge_tts

RETRIES = 4


def probe_duration(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", path],
        capture_output=True, text=True, check=True).stdout.strip()
    return float(out)


async def _synth(text, voice, rate, pitch, media, boundaries):
    last = None
    for attempt in range(RETRIES):
        try:
            audio = bytearray()
            comm = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch,
                                        boundary="WordBoundary")
            async for chunk in comm.stream():
                kind = chunk.get("type")
                if kind == "audio":
                    audio.extend(chunk["data"])
                elif kind == "WordBoundary":
                    # offsets arrive in 100ns ticks
                    boundaries.append({
                        "t0": chunk["offset"] / 1e7,
                        "t1": (chunk["offset"] + chunk["duration"]) / 1e7,
                        "w": chunk["text"],
                    })
            if not audio:
                raise RuntimeError("empty audio")
            with open(media, "wb") as fh:
                fh.write(audio)
            return
        except Exception as exc:  # network hiccups are normal with edge-tts
            last = exc
            boundaries.clear()
            await asyncio.sleep(2 + attempt * 3)
    raise RuntimeError(f"edge-tts failed after {RETRIES} tries: {last}")


def run_from_files(cfg, force=False):
    """voice.mode: files - take pre-voiced segments instead of synthesising.

    cfg["voice_dir"] holds tide_seg_01.wav ... in the same order as the scenes.
    Used when the voice comes from somewhere else (a Gemini voice, a studio
    take), so the pipeline still owns timing, captions, render and mix.
    """
    p = paths_of(cfg)
    os.makedirs(p["tts"], exist_ok=True)
    meta = {}
    src_dir = cfg["voice_dir"]
    exts = (".wav", ".flac", ".mp3", ".m4a", ".ogg")
    for sc in cfg["scenes"]:
        name = sc.get("voice_file")
        if not name:
            raise SystemExit(f"scene {sc['id']}: voice.mode=files needs a voice_file")
        src = os.path.join(src_dir, name)
        if not os.path.exists(src):
            raise SystemExit(f"scene {sc['id']}: voiced file not found: {src}")
        dst = os.path.join(p["tts"], f"s{sc['id']}.wav")
        if not os.path.exists(dst) or force:
            # normalise every take to 48k mono so the rest of the pipeline is
            # blind to what the source format was
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, "-ac", "1",
                            "-ar", "48000", "-c:a", "pcm_s16le", dst], check=True)
        dur = probe_duration(dst)
        meta[str(sc["id"])] = {"dur": round(dur, 3), "file": dst, "boundaries": [],
                               "voice": "files", "rate": "0%"}
        print(f"  scene {sc['id']}: {name} -> {dur:.2f}s")
    json.dump(meta, open(os.path.join(p["tts"], "tts.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    return meta


async def _run(cfg, p, force):
    os.makedirs(p["tts"], exist_ok=True)
    meta_path = os.path.join(p["tts"], "tts.json")
    meta = {}
    if os.path.exists(meta_path) and not force:
        meta = json.load(open(meta_path, encoding="utf-8"))
    for sc in cfg["scenes"]:
        key = str(sc["id"])
        media = os.path.join(p["tts"], f"s{sc['id']}.mp3")
        if key in meta and os.path.exists(media) and not force:
            print(f"  scene {sc['id']}: cached ({meta[key]['dur']:.2f}s)")
            continue
        bounds = []
        await _synth(sc["text"], cfg["voice"], cfg["rate"], cfg["pitch"], media, bounds)
        dur = probe_duration(media)
        meta[key] = {"dur": round(dur, 3), "file": media, "boundaries": bounds,
                     "voice": cfg["voice"], "rate": cfg["rate"]}
        print(f"  scene {sc['id']}: {dur:.2f}s, {len(bounds)} word boundaries")
        json.dump(meta, open(meta_path, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
    return meta


def run(cfg, force=False):
    if cfg.get("voice_mode") == "files":
        print("[tts] pre-voiced segments from", cfg.get("voice_dir"))
        return run_from_files(cfg, force)
    print("[tts] edge-tts", cfg["voice"], cfg["rate"])
    meta = asyncio.run(_run(cfg, paths_of(cfg), force))
    total = sum(meta[str(s["id"])]["dur"] for s in cfg["scenes"])
    total += cfg["gap"] * (len(cfg["scenes"]) - 1)
    print(f"[tts] speech {total:.2f}s over {len(cfg['scenes'])} scenes")
    return meta


def paths_of(cfg):
    from .config import paths
    return paths(cfg)
