#!/usr/bin/env python3
"""Animated card layer: the Arabic line lands word by word, with the marker
sweeping under each word as it arrives.

Generates one RGBA PNG per video frame, cropped to the card band, so the
assembly step can overlay it at a fixed y offset.

    python3 tools/card_anim.py --line "..." --frames 184 --fps 24 --out DIR \
        --size 1080x1920 --band-y FILE

Arabic is shaped by raqm (Pillow direction="rtl", language="ar"), one shaped
run per word, laid out right to left. Words never join across a space in
Arabic, so shaping per word keeps every join intact.
"""
import argparse
import math
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

CARD = (248, 232, 200)
YELLOW = (251, 202, 67)
INK = (46, 28, 9)
FONTS = ["Tajawal-Black.ttf", "Almarai-Bold.ttf", "Tajawal-Bold.ttf"]


def pick_font(fonts_dir, size):
    for n in FONTS:
        p = os.path.join(fonts_dir, n)
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    raise SystemExit("no Arabic font found in " + fonts_dir)


def onsets_from_wav(path, n_words, frame=0.01, thr_ratio=0.09, min_seg=0.09):
    """Word onsets from the voice take: speech regions, then merge the smallest
    gaps until the count matches the number of words in the line."""
    import array, wave
    w = wave.open(path, "rb")
    sr, ch, sw = w.getframerate(), w.getnchannels(), w.getsampwidth()
    raw = w.readframes(w.getnframes())
    w.close()
    if sw != 2:
        return []
    a = array.array("h")
    a.frombytes(raw)
    if ch > 1:
        a = array.array("h", a[::ch])
    step = max(1, int(sr * frame))
    rms = []
    for k in range(0, len(a) - step, step):
        chunk = a[k:k + step]
        rms.append(math.sqrt(sum(v * v for v in chunk) / len(chunk)))
    if not rms:
        return []
    thr = max(rms) * thr_ratio
    segs, on = [], None
    for k, v in enumerate(rms):
        if v > thr and on is None:
            on = k
        elif v <= thr and on is not None:
            if (k - on) * frame >= min_seg:
                segs.append([on * frame, k * frame])
            on = None
    if on is not None:
        segs.append([on * frame, len(rms) * frame])
    if not segs:
        return []
    while len(segs) > n_words:
        gaps = sorted((segs[i + 1][0] - segs[i][1], i) for i in range(len(segs) - 1))
        i = gaps[0][1]
        segs[i][1] = segs[i + 1][1]
        del segs[i + 1]
    # a fast line can have fewer speech regions than words: split the longest
    # regions in half until every word has a region, so onsets stay anchored to
    # the parts of the take where he is actually talking
    while len(segs) < n_words:
        j = max(range(len(segs)), key=lambda i: segs[i][1] - segs[i][0])
        a, b = segs[j]
        if b - a < 0.08:
            return []
        m = (a + b) / 2
        segs[j:j + 1] = [[a, m], [m, b]]
    return [s[0] for s in segs]


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def spring(dt):
    """Scale factor for a word dt seconds after it lands."""
    if dt < 0:
        return 0.0
    return 1.0 + 0.24 * math.exp(-9.0 * dt) * math.sin(26.0 * dt)


def measure(draw, words, f):
    return [(w, draw.textlength(w, font=f, direction="rtl", language="ar")) for w in words]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--line", required=True)
    ap.add_argument("--frames", type=int, required=True)
    ap.add_argument("--fps", type=float, default=24)
    ap.add_argument("--out", required=True)
    ap.add_argument("--size", default="1080x1920")
    ap.add_argument("--fonts", default="assets/fonts")
    ap.add_argument("--band-y-out", default="", help="write the band y offset here")
    ap.add_argument("--wav", default="", help="voice take: word timings come from it")
    a = ap.parse_args()

    W, H = [int(v) for v in a.size.split("x")]
    dur = a.frames / a.fps
    words = [w for w in a.line.split() if w]
    probe = Image.new("RGBA", (8, 8))
    pd = ImageDraw.Draw(probe)

    cw = int(W * 0.88)
    pad_x, pad_y = int(W * 0.05), int(H * 0.022)
    max_text_w = cw - pad_x * 2
    size = int(W * 0.062)
    while size > int(W * 0.030):
        f = pick_font(a.fonts, size)
        parts = measure(pd, words, f)
        total = sum(w for _, w in parts) + (len(words) - 1) * size * 0.30
        if total <= max_text_w:
            break
        size -= 2
    f = pick_font(a.fonts, size)
    parts = measure(pd, words, f)
    gap = size * 0.30
    total = sum(w for _, w in parts) + (len(words) - 1) * gap
    th = f.getbbox("نق", direction="rtl", language="ar")
    th_ = th[3] - th[1]

    cw_used = max(total + pad_x * 2, int(W * 0.55))
    ch = th_ + pad_y * 2
    x0 = (W - cw_used) / 2
    y1 = H * 0.92
    y0 = y1 - ch
    band_top = int(y0 - size * 1.1)
    band_top = max(0, band_top)
    band_h = int(min(H - band_top, ch + size * 1.6))

    # the block is centred in the card; words fill it right to left
    right = x0 + (cw_used + total) / 2
    xs = []
    x = right
    for w, wd in parts:
        xs.append((x - wd, w, wd))
        x -= wd + gap

    # word timing: from the voice take when we have it, so each word lands when
    # it is actually spoken; otherwise spread by word length inside the beat
    lands = onsets_from_wav(a.wav, len(words)) if a.wav else []
    if lands:
        lands = [max(0.10, t) for t in lands]
        print("[card_anim] word onsets from voice: "
              + str([round(t, 2) for t in lands]), flush=True)
    else:
        lead = 0.16
        span = max(0.4, dur * 0.66 - lead)
        weights = [max(2, len(w)) for w, _ in parts]
        tot_w = sum(weights)
        lands, acc = [], 0.0
        for wt in weights:
            lands.append(lead + span * (acc / tot_w))
            acc += wt

    os.makedirs(a.out, exist_ok=True)
    skew = int(W * 0.008)
    for i in range(a.frames):
        t = i / a.fps
        band = Image.new("RGBA", (W, band_h), (0, 0, 0, 0))
        d = ImageDraw.Draw(band)

        # plate: enter over 0.28 s, leave over the last 0.30 s
        pin = ease_out(t / 0.28)
        pout = 1.0 if dur - t > 0.30 else max(0.0, (dur - t) / 0.30)
        palpha = int(252 * min(pin, pout))
        pscale = 0.94 + 0.06 * pin
        pw, ph = cw_used * pscale, ch * pscale
        px = (W - pw) / 2
        py = (y0 - band_top) + (ch - ph) / 2
        plate = Image.new("RGBA", (W, band_h), (0, 0, 0, 0))
        pdd = ImageDraw.Draw(plate)
        r = int(W * 0.013)
        pdd.rounded_rectangle([px, py, px + pw, py + ph], radius=r,
                              fill=CARD + (palpha,),
                              outline=(196, 176, 148, palpha), width=2)
        band = Image.alpha_composite(band, plate)
        d = ImageDraw.Draw(band)

        ty = (y0 - band_top) + pad_y - th[1]
        for k, (wx, word, wd) in enumerate(xs):
            dt = t - lands[k]
            if dt < 0:
                continue
            s = spring(dt)
            alpha = min(1.0, dt / 0.10)
            # marker band under the word, sweeping right to left as it lands
            g = ease_out((dt - 0.05) / 0.20)
            if g > 0:
                ext = gap * 0.55
                sw = max(1.0, (wd + W * 0.014 + ext * 2) * g)
                sy = ty + th_ * 0.92
                sh = th_ * 0.52
                xb = wx + wd + W * 0.007 + ext - sw
                d.polygon([(xb, sy + sh), (xb + skew, sy),
                           (xb + sw + skew, sy + 3), (xb + sw, sy + sh + 3)],
                          fill=YELLOW + (int(238 * alpha),))
            # word: shadow then ink, scaled about its own baseline centre
            wimg = Image.new("RGBA", (int(wd) + 8, int(th_ * 2.2)), (0, 0, 0, 0))
            wd_ = ImageDraw.Draw(wimg)
            wd_.text((4, int(th_ * 0.5)), word, font=f, fill=INK + (255,),
                     direction="rtl", language="ar")
            shadow = Image.new("RGBA", wimg.size, (0, 0, 0, 0))
            shadow.paste((0, 0, 0, 120), (0, 0), wimg)
            shadow = shadow.filter(ImageFilter.GaussianBlur(3))
            if alpha < 1.0:
                al = wimg.split()[3].point(lambda v: int(v * alpha))
                wimg.putalpha(al)
                shadow.putalpha(shadow.split()[3].point(lambda v: int(v * alpha)))
            sw_, sh_ = int(wimg.width * s), int(wimg.height * s)
            if sw_ > 0 and sh_ > 0:
                w2 = wimg.resize((sw_, sh_), Image.LANCZOS)
                s2 = shadow.resize((sw_, sh_), Image.LANCZOS)
                ox = int(wx + (wimg.width - sw_) / 2) - 4
                oy = int(ty + (wimg.height - sh_) / 2) + int(th_ * 0.5) - int(th_ * 0.5)
                band.alpha_composite(s2, (max(0, ox), max(0, oy + 4)))
                band.alpha_composite(w2, (max(0, ox), max(0, oy)))
        band.save(os.path.join(a.out, f"c_{i:05d}.png"))

    if a.band_y_out:
        with open(a.band_y_out, "w") as fh:
            fh.write(str(band_top))
    print(f"[card_anim] {a.frames} frames, band y={band_top} h={band_h} "
          f"words={len(words)} font={size}px -> {a.out}")


if __name__ == "__main__":
    main()
