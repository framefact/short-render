"""Step 5 - karaoke captions: an ASS file with per-word fills, plus an SRT.

Chunks break on a pause, on max_words, or when the line would get too wide.
Each word fills with the highlight colour as it is spoken (\\kf), which is
what makes the captions read as karaoke rather than plain subtitles.
"""
import json
import os

from .config import paths


def _ts(t):
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def _srt_ts(t):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _bgr(rgb):
    r, g, b = rgb
    return f"&H00{b:02X}{g:02X}{r:02X}"


def chunk_words(words, max_words=3, max_chars=17, pause=0.32):
    chunks, cur = [], []
    for w in words:
        gap = 0.0 if not cur else w["t0"] - cur[-1]["t1"]
        width = sum(len(x["w"]) + 1 for x in cur) + len(w["w"])
        if cur and (gap > pause or width > max_chars or len(cur) >= max_words):
            chunks.append(cur)
            cur = []
        cur.append(w)
    if cur:
        chunks.append(cur)
    return chunks


def build_ass(cfg, timing):
    c = cfg["captions"]
    size = cfg["size"]
    white = "&H00FFFFFF"
    gold = _bgr(c["highlight_rgb"])
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {size[0]}
PlayResY: {size[1]}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{c['font']},{c['size']},{white},{gold},&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,{c['outline']},3,2,64,64,{c['margin_v']},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []
    chunks = chunk_words(timing["words"], c["max_words"], c["max_chars"])
    spans = []
    for ch in chunks:
        spans.append([max(0.0, ch[0]["t0"] - 0.07), ch[-1]["t1"] + 0.12])
    # never let two lines sit on screen at once: cut a line where the next starts
    for i in range(len(spans) - 1):
        spans[i][1] = min(spans[i][1], spans[i + 1][0] - 0.02)
    for ch, (t0, t1) in zip(chunks, spans):
        body, prev = "", t0
        for w in ch:
            cs = max(4, int(round((w["t0"] - prev) * 100)))
            # RLM around every word: without it libass resolves the bidi order of
            # each karaoke run on its own and an Arabic full stop jumps to the
            # wrong end of the line
            body += "{\\kf%d}\u200f%s\u200f " % (cs, w["w"])
            prev = w["t0"]
        events.append(f"Dialogue: 0,{_ts(t0)},{_ts(t1)},Cap,,0,0,0,,"
                      f"{{\\fad(90,90)}}\u200f{body.rstrip()}\u200f")
    return head + "\n".join(events) + "\n", chunks


def build_srt(chunks):
    out = []
    for i, ch in enumerate(chunks, 1):
        t0 = max(0.0, ch[0]["t0"] - 0.07)
        t1 = ch[-1]["t1"] + 0.12
        text = " ".join(w["w"] for w in ch)
        out.append(f"{i}\n{_srt_ts(t0)} --> {_srt_ts(t1)}\n{text}\n")
    return "\n".join(out)


def run(cfg, timing):
    p = paths(cfg)
    if not cfg["captions"]["enabled"]:
        print("[captions] disabled in config")
        return None
    ass, chunks = build_ass(cfg, timing)
    with open(p["caps"], "w", encoding="utf-8") as fh:
        fh.write(ass)
    with open(p["srt"], "w", encoding="utf-8") as fh:
        fh.write(build_srt(chunks))
    covered = sum(c[-1]["t1"] - c[0]["t0"] for c in chunks)
    print(f"[captions] {len(chunks)} lines, {len(timing['words'])} words, "
          f"speech covered {covered:.1f}s")
    return p["caps"]
