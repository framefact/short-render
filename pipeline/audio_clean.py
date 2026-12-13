"""Step 2 - assemble the voice track, denoise it, normalise loudness.

Order matters: concatenate the scene takes first, so DeepFilterNet and the
loudness pass see one continuous signal and the pauses stay untouched.
"""
import json
import os
import shutil
import subprocess
import sys

import numpy as np

from .config import paths

SR = 48000


def load(path):
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "1",
         "-ar", str(SR), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32)


def write_wav(path, x, channels=1):
    x = np.clip(x, -1.0, 1.0)
    pcm = (x * 32767).astype(np.int16).tobytes()
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "s16le", "-ar", str(SR),
         "-ac", str(channels), "-i", "-", path], input=pcm, check=True)


def assemble(cfg, meta, out):
    total = sum(meta[str(s["id"])]["dur"] for s in cfg["scenes"])
    total += cfg["gap"] * (len(cfg["scenes"]) - 1) + cfg["tail"]
    buf = np.zeros(int(total * SR) + SR // 2, np.float32)
    t = 0.0
    for sc in cfg["scenes"]:
        entry = meta[str(sc["id"])]
        audio = load(entry["file"])
        i0 = int(t * SR)
        buf[i0:i0 + len(audio)] += audio
        t += entry["dur"] + cfg["gap"]
    write_wav(out, buf)
    return total


def _tool(name):
    """Find a console script next to the running interpreter, then on PATH."""
    local = os.path.join(os.path.dirname(sys.executable), name)
    if os.path.exists(local):
        return local
    return shutil.which(name)


def denoise(src, work):
    """DeepFilterNet3 if it is installed; otherwise leave the signal alone."""
    exe = os.environ.get("DFN_BIN") or _tool("deepFilter")
    if not exe:
        print("[clean] DeepFilterNet not installed - keeping raw voice")
        return src
    r = subprocess.run([exe, src, "-o", work], capture_output=True, text=True)
    cand = os.path.join(work, os.path.basename(src).replace(".wav", "_DeepFilterNet3.wav"))
    if os.path.exists(cand):
        print("[clean] DeepFilterNet3 ok")
        return cand
    print("[clean] DeepFilterNet failed, keeping raw voice:", r.stderr.strip()[-300:])
    return src


def loudness(path):
    r = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", path, "-af", "ebur128=framelog=quiet",
         "-f", "null", "-"], capture_output=True, text=True)
    vals = {}
    for line in r.stderr.splitlines():
        for key in ("I:", "Peak:"):
            if line.strip().startswith(key):
                vals[key.strip(":")] = line.split(key)[1].strip()
    return vals


def normalise(cfg, src, out):
    """ffmpeg-normalize when available, plain ffmpeg loudnorm otherwise."""
    target = cfg["lufs"]
    exe = os.environ.get("FFMPEG_NORMALIZE") or _tool("ffmpeg-normalize")
    if exe:
        r = subprocess.run(
            [exe, src, "-o", out, "-t", str(target), "-c:a", "pcm_s16le",
             "--normalization-type", "ebu", "-f", "-q"],
            capture_output=True, text=True)
        if os.path.exists(out):
            print(f"[clean] ffmpeg-normalize -> {target} LUFS")
            return out
        print("[clean] ffmpeg-normalize failed:", r.stderr.strip()[-300:])
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", src, "-af",
         f"loudnorm=I={target}:TP=-1.5:LRA=11", "-c:a", "pcm_s16le", out],
        check=True)
    print(f"[clean] ffmpeg loudnorm -> {target} LUFS")
    return out


def run(cfg):
    p = paths(cfg)
    meta = json.load(open(os.path.join(p["tts"], "tts.json"), encoding="utf-8"))
    total = assemble(cfg, meta, p["voice_raw"])
    print(f"[clean] voice track {total:.2f}s")
    cleaned = denoise(p["voice_raw"], p["build"])
    normalise(cfg, cleaned, p["voice"])
    print("[clean] measured", loudness(p["voice"]))
    return p["voice"]
