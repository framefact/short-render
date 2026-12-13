"""Step 6 - procedural sound design under the voice, then the final mix.

No music: a whoosh on every scene change, a soft low hit on the hook, a ting
on the first reveal. Everything is synthesised with numpy, so the repo needs
no audio assets.
"""
import json
import os

import numpy as np

from .audio_clean import SR, load, loudness, normalise, write_wav
from .config import paths


def _bands(noise, sr, edges):
    spec = np.fft.rfft(noise)
    freqs = np.fft.rfftfreq(len(noise), 1 / sr)
    out = []
    for lo, hi in edges:
        mask = (freqs >= lo) & (freqs < hi)
        out.append(np.fft.irfft(spec * mask, len(noise)))
    return out


def whoosh(sr, dur=0.55, f_lo=400, f_hi=3200, bands=7):
    n = int(dur * sr)
    t = np.linspace(0, 1, n, endpoint=False)
    noise = np.random.default_rng(7).normal(0, 1, n)
    edges = [(f_lo * (f_hi / f_lo) ** (k / bands),
              f_lo * (f_hi / f_lo) ** ((k + 1) / bands)) for k in range(bands)]
    parts = _bands(noise, sr, edges)
    sig = np.zeros(n)
    for k, part in enumerate(parts):
        centre = k / max(1, bands - 1)
        env = np.exp(-((t - centre) ** 2) / (2 * 0.22 ** 2))
        sig += part * env * (1.0 - 0.4 * centre)
    shape = np.sin(np.pi * np.clip(t, 0, 1)) ** 1.6
    sig = sig * shape
    return (sig / (np.abs(sig).max() + 1e-9)).astype(np.float32)


def hit(sr, dur=0.45):
    n = int(dur * sr)
    t = np.linspace(0, dur, n, endpoint=False)
    body = np.sin(2 * np.pi * 62 * t) * np.exp(-t * 11)
    body += 0.35 * np.sin(2 * np.pi * 120 * t) * np.exp(-t * 16)
    click = np.random.default_rng(3).normal(0, 1, n) * np.exp(-t * 60) * 0.22
    sig = body + click
    return (sig / (np.abs(sig).max() + 1e-9)).astype(np.float32)


def ting(sr, freq=1320.0, dur=0.7):
    n = int(dur * sr)
    t = np.linspace(0, dur, n, endpoint=False)
    sig = np.sin(2 * np.pi * freq * t) * np.exp(-t * 5.5)
    sig += 0.4 * np.sin(2 * np.pi * freq * 1.5 * t) * np.exp(-t * 7)
    return (sig / (np.abs(sig).max() + 1e-9)).astype(np.float32)


def _place(buf, sig, at, gain):
    i0 = int(at * SR)
    if i0 < 0 or i0 >= len(buf):
        return
    seg = sig[:max(0, len(buf) - i0)]
    buf[i0:i0 + len(seg)] += seg * gain


def run(cfg, timing):
    p = paths(cfg)
    snd = cfg["sound"]
    voice = load(p["voice"])
    mix = voice.copy()
    if snd["enabled"]:
        w, h, g = whoosh(SR), hit(SR), ting(SR)
        scenes = timing["scenes"]
        for i, sc in enumerate(scenes):
            if i > 0:
                _place(mix, w, sc["start"] - 0.28, snd["whoosh_gain"])
            _place(mix, h, sc["start"] + 0.16,
                   snd["hit_gain"] if i == 0 else snd["hit_gain"] * 0.6)
        if len(scenes) > 1:
            _place(mix, g, scenes[1]["start"] + 1.5, snd["ting_gain"])
        print(f"[sound] {len(scenes)} scene changes, whoosh+hit, 1 ting")
    raw = os.path.join(p["build"], "mix_raw.wav")
    write_wav(raw, mix)
    normalise(cfg, raw, p["mix"])
    print("[sound] mix", loudness(p["mix"]))
    return p["mix"]
