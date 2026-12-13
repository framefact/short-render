"""Step 3 - render the motion-graphics frames and pipe them into ffmpeg.

Nothing here is a slide: every scene gets a drifting mesh-gradient background
with film grain and slow particles, type that enters with an overshoot, a
camera that creeps in, and a short crossfade with a dip between scenes.
Frames go straight into an ffmpeg pipe, so no PNG sequence hits the disk.
"""
import json
import math
import os
import subprocess

import numpy as np
from . import scene_paint, vector
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .config import paths

HERE = os.path.dirname(os.path.abspath(__file__))


# ---------------------------------------------------------------- helpers
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease_out(t):
    return 1 - (1 - clamp(t)) ** 3


def ease_in_out(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def overshoot(t):
    t = clamp(t)
    return 1 + 2.4 * (t - 1) ** 3 + 1.4 * (t - 1) ** 2


class Fonts:
    def __init__(self, cfg):
        self.dir = cfg["fonts_dir"]
        self.map = cfg["fonts"]
        self.cache = {}

    def get(self, role, size):
        name = self.map.get(role, self.map["bold"])
        key = (name, size)
        if key not in self.cache:
            path = os.path.join(self.dir, name + ".ttf")
            if not os.path.exists(path):
                raise SystemExit(
                    f"font missing: {path}\nrun ./setup.sh to fetch the fonts")
            self.cache[key] = ImageFont.truetype(path, size)
        return self.cache[key]


SPRITES = {}


def sprite(text, font, fill, outline=0, shadow=True, spacing=18, pad_extra=0):
    """Render one line/block of text to an RGBA sprite, cached."""
    key = (text, font.path, font.size, fill, outline, shadow, spacing)
    if key in SPRITES:
        return SPRITES[key]
    probe = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    box = probe.multiline_textbbox((0, 0), text, font=font, direction="rtl",
                                   language="ar", spacing=spacing, align="center")
    pad = outline + 26 + pad_extra
    w = int(box[2] - box[0]) + pad * 2
    h = int(box[3] - box[1]) + pad * 2
    txt = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(txt)
    d.multiline_text((w / 2, h / 2), text, font=font, fill=tuple(fill) + (255,),
                     anchor="mm", direction="rtl", language="ar",
                     spacing=spacing, align="center")
    alpha = txt.getchannel("A")
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if shadow:
        sh = alpha.filter(ImageFilter.GaussianBlur(9)).point(lambda v: int(v * 0.6))
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 255))
        layer.putalpha(sh)
        out.alpha_composite(layer, (0, 8))
    if outline > 0:
        # dilate the glyph mask instead of drawing a stroke: Pillow's stroke
        # path double-draws Arabic and breaks the joins
        ol = alpha.filter(ImageFilter.MaxFilter(outline * 2 + 1))
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 255))
        layer.putalpha(ol)
        out.alpha_composite(layer)
    out.alpha_composite(txt)
    SPRITES[key] = out
    return out


def paste(base, spr, cx, cy, alpha=1.0, scale=1.0):
    if alpha <= 0.003:
        return
    if abs(scale - 1.0) > 0.002:
        w = max(1, int(spr.width * scale))
        h = max(1, int(spr.height * scale))
        spr = spr.resize((w, h), Image.LANCZOS)
    if alpha < 0.997:
        spr = spr.copy()
        spr.putalpha(spr.getchannel("A").point(lambda v: int(v * alpha)))
    base.alpha_composite(spr, (int(cx - spr.width / 2), int(cy - spr.height / 2)))


def fit_sprite(text, fonts, role, size, max_width, fill, outline=10, spacing=26,
               min_size=34):
    """Shrink the type until the line fits the frame instead of clipping."""
    spr = None
    while size > min_size:
        spr = sprite(text, fonts.get(role, size), fill, outline=outline, spacing=spacing)
        if spr.width <= max_width:
            return spr
        size = int(size * 0.94)
    return spr


# ---------------------------------------------------------------- background
class Backdrop:
    """Mesh gradient + grain + particles + vignette, baked once per video.

    The zoom is quantised to a handful of steps and each step is rendered up
    front, so a frame is a lookup and a text composite instead of a resize of
    a 2-megapixel image. That is the difference between ~110 ms and ~35 ms a
    frame on one CPU core.
    """

    ZOOMS = 6
    PHASES = 2

    def __init__(self, cfg, seed=11):
        self.W, self.H = cfg["size"]
        self.zoom_max = max(1e-4, cfg["render"]["zoom"])
        scale = 1.0 + self.zoom_max + 0.06
        bw, bh = int(self.W * scale), int(self.H * scale)
        th = cfg["theme_rgb"]
        rng = np.random.default_rng(seed)

        base = self._gradient(th["bg_top"], th["bg_bottom"], bw, bh)
        for cx, cy, rad, color, strength in [
                (0.28, 0.18, 0.62, th["accent2"], 0.30),
                (0.78, 0.34, 0.55, th["accent"], 0.20),
                (0.5, 0.86, 0.72, th["bg_bottom"], 0.45),
                (0.15, 0.72, 0.5, th["accent2"], 0.18)]:
            base = self._blob(base, cx, cy, rad, color, strength, bw, bh)
        big = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)).filter(
            ImageFilter.GaussianBlur(90))

        particles = self._particles(rng)
        vignette = self._vignette()
        grains = [rng.normal(0, 3.4, (self.H, self.W, 1)).astype(np.float32)
                  for _ in range(self.PHASES)]

        self.variants = []
        for k in range(self.ZOOMS):
            z = 1.0 + self.zoom_max * k / (self.ZOOMS - 1)
            cw, ch = int(bw / z), int(bh / z)
            ox, oy = (bw - cw) // 2, (bh - ch) // 2
            frame = big.crop((ox, oy, ox + cw, oy + ch)).resize(
                (self.W, self.H), Image.LANCZOS)
            arr = np.asarray(frame, np.float32) + particles
            arr = arr * vignette
            step = []
            for g in grains:
                step.append(Image.fromarray(
                    np.clip(arr + g, 0, 255).astype(np.uint8)).convert("RGB"))
            self.variants.append(step)

    def _gradient(self, top, bottom, bw, bh):
        y = np.linspace(0, 1, bh, dtype=np.float32)[:, None]
        grad = (np.array(top, np.float32)[None, None, :] * (1 - y[:, :, None])
                + np.array(bottom, np.float32)[None, None, :] * y[:, :, None])
        return np.repeat(grad, bw, axis=1)

    def _blob(self, img, cx, cy, rad, color, strength, bw, bh):
        yy, xx = np.mgrid[0:bh, 0:bw].astype(np.float32)
        d = np.sqrt(((xx / bw - cx) / rad) ** 2 + ((yy / bh - cy) / rad) ** 2)
        mask = np.clip(1 - d, 0, 1) ** 2 * strength
        return (img * (1 - mask[..., None])
                + np.array(color, np.float32)[None, None, :] * mask[..., None])

    def _vignette(self):
        yy, xx = np.mgrid[0:self.H, 0:self.W].astype(np.float32)
        d = np.sqrt(((xx / self.W - 0.5) / 0.62) ** 2
                    + ((yy / self.H - 0.5) / 0.62) ** 2)
        return np.clip(1.0 - 0.55 * np.clip(d - 0.55, 0, 1) ** 1.4, 0.35, 1.0)[..., None]

    def _particles(self, rng):
        n = 110
        xs = rng.uniform(0, 1, n)
        ys = rng.uniform(0, 1, n)
        rs = rng.uniform(0.8, 2.6, n)
        alphas = rng.uniform(0.12, 0.5, n)
        layer = np.zeros((self.H, self.W, 1), np.float32)
        for i in range(n):
            x0, y0 = int(xs[i] * self.W), int(ys[i] * self.H)
            r = rs[i]
            for dx in range(-int(r), int(r) + 1):
                for dy in range(-int(r), int(r) + 1):
                    if 0 <= x0 + dx < self.W and 0 <= y0 + dy < self.H:
                        layer[y0 + dy, x0 + dx, 0] += alphas[i] * max(
                            0.0, 1 - (dx * dx + dy * dy) / (r * r + 1e-6))
        return layer * 60.0

    def frame(self, t, zoom=0.0):
        k = int(round(clamp(zoom / self.zoom_max) * (self.ZOOMS - 1)))
        phase = (int(t * 12) // 2) % self.PHASES
        return self.variants[k][phase]


# ---------------------------------------------------------------- scenes
# ---------------------------------------------------------------- vector scenes
# The camera never stops and nothing is a held still: every shot is drawn at a
# slightly larger size and cropped by a slow push, so the whole frame drifts.
_VEC_CACHE = {}


def _vector_scene_flat(cfg, sc, fonts, tl, dur):
    W, H = cfg["size"]
    k = clamp(tl / max(dur, 0.001))
    push = float((sc.get("motion") or {}).get("push", 0.06))
    zoom = 1.0 + push * k
    big = _VEC_CACHE.get((sc["id"], "base"))
    if big is None:
        # render once at the largest size the push will need, then crop per frame
        bw, bh = int(W * (1 + abs(push) + 0.02)), int(H * (1 + abs(push) + 0.02))
        big = vector.draw_scene(bw, bh, sc["diagram"], 0.0, cfg["fonts_dir"])
        _VEC_CACHE[(sc["id"], "base")] = (bw, bh, sc["diagram"], big)
        big = (bw, bh, sc["diagram"], big)
    bw, bh, diagram, base_big = big
    # the diagram animates, so it is drawn per frame at the big size
    frame = vector.draw_scene(bw, bh, diagram, k, cfg["fonts_dir"])
    # fill the frame: the diagram stage leaves the lower third empty on a
    # cream backdrop, so crop in and scale the subject up to the card
    fit = float(sc.get("fill") or (cfg.get("render") or {}).get("fill", 1.0))
    if fit and fit != 1.0:
        mx, my = bw * 0.055 * (fit - 1.0) / 0.2, bh * 0.115 * (fit - 1.0) / 0.2
        # bias moves the crop window: a top-heavy diagram (a heart band, an
        # arrow) is cropped harder above so the subject lands mid-frame
        bias = float(sc.get("crop_bias", 0.286))
        top = my * 1.4 * bias
        frame = frame.crop((int(mx), int(top), int(bw - mx), int(bh - my * 1.4 * (1 - bias))))
        bw, bh = frame.size
    cw, ch = int(bw / zoom), int(bh / zoom)
    ox = int((bw - cw) * (0.5 + 0.06 * (k - 0.5)))
    oy = int((bh - ch) * (0.5 - 0.04 * (k - 0.5)))
    ox = max(0, min(bw - cw, ox))
    oy = max(0, min(bh - ch, oy))
    out = frame.crop((ox, oy, ox + cw, oy + ch)).resize((W, H), Image.BILINEAR)

    # the English line, when the scene carries one
    latin = sc.get("latin") or ""
    if latin:
        out = _english_line(out, cfg, latin, k)

    # cards: one phrase at a time, changing faster than the pictures
    cards = sc.get("cards") or []
    if cards:
        span = dur / len(cards)
        idx = min(len(cards) - 1, int(tl / span))
        card = cards[idx]
        local = (tl - idx * span) / span
        # the card slides in over the first 12% of its own beat
        ck = clamp(local / 0.12) if local < 0.12 else 1.0
        vector.card(out, cfg["fonts_dir"], card["text"],
                    highlight=card.get("highlight"), k=ck)
    return out


def _vector_scene_paint(cfg, sc, fonts, tl, dur):
    """A painted scene: soft water, a lit body, an eased camera crop, then the
    Arabic card and the English line drawn at final size so the type never
    softens with the picture."""
    W, H = cfg["size"]
    k = clamp(tl / max(dur, 0.001))
    push = float((sc.get("motion") or {}).get("push", 0.06))
    e = k * k * (3.0 - 2.0 * k)                     # eased, never linear
    zoom = 1.0 + push * e
    bw, bh = int(round(W * (1.0 + push + 0.02))), int(round(H * (1.0 + push + 0.02)))
    frame = scene_paint.frame(cfg, sc, tl, dur, bw, bh, with_card=False)
    cw, ch = int(bw / zoom), int(bh / zoom)
    ox = int((bw - cw) * (0.5 + 0.06 * (e - 0.5)))
    oy = int((bh - ch) * (0.5 - 0.045 * (e - 0.5)))
    ox = max(0, min(bw - cw, ox))
    oy = max(0, min(bh - ch, oy))
    out = frame.crop((ox, oy, ox + cw, oy + ch)).resize((W, H), Image.BILINEAR)

    latin = sc.get("latin") or ""
    if latin:
        out = _english_line(out, cfg, latin, k)

    cards = sc.get("cards") or []
    if cards:
        span = dur / len(cards)
        idx = min(len(cards) - 1, int(tl / span))
        card = cards[idx]
        local = (tl - idx * span) / span
        ck = clamp(local / 0.12) if local < 0.12 else 1.0
        vector.card(out, cfg["fonts_dir"], card["text"],
                    highlight=card.get("highlight"), k=ck)
    return out


def _english_line(img, cfg, text, k):
    """The English line, set small above the Arabic card: letterspaced caps,
    a thin rule on each side, faded in over the first beat."""
    W, H = img.size
    a = clamp(k / 0.25)
    if a <= 0.01:
        return img
    size = int(W * 0.032)
    try:
        f = ImageFont.truetype(f"{cfg['fonts_dir']}/Almarai-Regular.ttf", size)
    except Exception:
        f = ImageFont.load_default()
    text = text.upper()
    sp = int(size * 0.18)
    widths = [f.getlength(ch) for ch in text]
    tw = sum(widths) + sp * (len(text) - 1)
    while tw > W * 0.78 and size > 10:
        size = int(size * 0.94)
        f = ImageFont.truetype(f"{cfg['fonts_dir']}/Almarai-Regular.ttf", size)
        widths = [f.getlength(ch) for ch in text]
        tw = sum(widths) + sp * (len(text) - 1)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    y = int(H * 0.800)
    # a soft plate behind the line so it never sits on a diagram guide
    pad = int(size * 0.55)
    d.rounded_rectangle([(W - tw) / 2 - pad, y - pad * 0.5, (W + tw) / 2 + pad, y + size * 1.5],
                        radius=int(size * 0.4), fill=(242, 232, 208, 255))
    x = (W - tw) / 2
    col = (46, 28, 9, int(225 * a))
    for ch, w in zip(text, widths):
        d.text((x, y), ch, font=f, fill=col)
        x += w + sp
    return Image.alpha_composite(img.convert("RGBA"), layer)


def scene_image(cfg, backdrop, fonts, sc, tl, dur, idx):
    """Compose one scene at local time tl (0..dur)."""
    W, H = cfg["size"]
    th = cfg["theme_rgb"]
    if sc["kind"] == "photo":
        return _photo_scene(cfg, sc, fonts, tl, dur)
    if sc["kind"] == "vector":
        engine = (cfg.get("render") or {}).get("scene_engine", "vector")
        if engine == "paint":
            return _vector_scene_paint(cfg, sc, fonts, tl, dur)
        return _vector_scene_flat(cfg, sc, fonts, tl, dur)
    photo = backdrop.frame(tl, zoom=cfg["render"]["zoom"] * (tl / max(dur, 0.1)))
    base = photo.convert("RGBA")

    if sc["kind"] == "image":
        base = _photo_layer(cfg, sc, base, tl, dur)

    def enter(t_in, delay=0.0, dur_in=0.5):
        return ease_out((t_in - delay) / dur_in)

    exit_fade = 1.0 - clamp((tl - (dur - 0.22)) / 0.22) * 0.0  # exits handled by the dip
    kicker = sc["kicker"]
    headline = sc["headline"]
    latin = sc["latin"]

    if sc["kind"] == "title":
        y_kick, y_head, y_latin = 560, 830, 1130
        head_size = 108
    elif sc["kind"] == "image":
        y_kick, y_head, y_latin = 1170, 1340, 1510
        head_size = 70
    elif sc["kind"] == "list":
        y_kick, y_head, y_latin = 470, 600, 0
        head_size = 76
    else:
        y_kick, y_head, y_latin = 620, 800, 1050
        head_size = 92

    if kicker:
        e = enter(tl, 0.05)
        _rule(base, W / 2, y_kick - 58, 120 * e, th["accent"], int(3 * e))
        spr = fit_sprite(kicker, fonts, "bold", 44, W * 0.7, th["accent"],
                         outline=0, spacing=26, min_size=28)
        paste(base, spr, W / 2, y_kick, alpha=e, scale=0.94 + 0.06 * e)
    if headline:
        e = enter(tl, 0.16)
        spr = fit_sprite(headline, fonts, "headline", head_size, W * 0.86,
                         th["text"], outline=10, spacing=26)
        paste(base, spr, W / 2, y_head, alpha=e, scale=overshoot(e) if e < 1 else 1.0)
    if latin and y_latin:
        e = enter(tl, 0.34)
        spr = fit_sprite(latin, fonts, "regular", 40, W * 0.82, th["muted"],
                         outline=0, spacing=30, min_size=24)
        paste(base, spr, W / 2, y_latin, alpha=e * 0.9, scale=0.98 + 0.02 * e)
    if sc["kind"] == "list":
        for i, item in enumerate(sc["items"]):
            e = enter(tl, 0.45 + i * 0.55, 0.45)
            if e <= 0:
                continue
            y = 900 + i * 170
            _dot(base, 120, y, 9 * e, th["accent"])
            spr = fit_sprite(item, fonts, "bold", 58, W * 0.78, th["text"],
                             outline=8, spacing=18)
            paste(base, spr, W / 2 + 40, y, alpha=e, scale=0.97 + 0.03 * e)
    return base


# ---------------------------------------------------------------- photo scenes
# Real photographic material with a designed layer on top: the camera never
# stops moving, the subject cutout floats on its own parallax, and one animated
# element per scene carries the meaning. Type is a layer here, not the scene.
_PREP = {}


def _cut_subject(img):
    """Cut a photo subject out of its background.

    A scene's "subject" is meant to be a cut-out PNG. When it is a plain photo,
    pasting it shows as a visible square over the background, so an opaque
    subject is cut with rembg here, and dropped entirely when rembg is not
    installed rather than drawn as a square.
    """
    try:
        from rembg import remove
    except Exception:
        print("  subject skipped: rembg not installed, an uncut photo would "
              "show as a square")
        return None
    try:
        return remove(img.convert("RGBA"))
    except Exception as exc:
        print(f"  subject skipped: rembg failed ({type(exc).__name__})")
        return None


def _is_opaque(img):
    alpha = img.convert("RGBA").getchannel("A")
    lo, hi = alpha.getextrema()
    return lo > 250



def leave(tl, dur, span=0.42):
    """1 while the scene plays, falling to 0 in its last moments.

    Type that only appears and then sits there is what makes a cut feel dead;
    everything on screen now slides out and fades before the crossfade.
    """
    return clamp((dur - tl) / span)

def _prep_photo(sc, W, H):
    key = (sc["id"], W, H)
    if key in _PREP:
        return _PREP[key]
    big_w, big_h = int(W * 1.3), int(H * 1.3)
    bg = Image.open(sc.get("_bg") or sc["bg"]).convert("RGB")
    s = max(big_w / bg.width, big_h / bg.height)
    bg = bg.resize((max(big_w, int(bg.width * s)), max(big_h, int(bg.height * s))),
                   Image.LANCZOS)
    left = (bg.width - big_w) // 2
    top = int((bg.height - big_h) * 0.45)
    bg = bg.crop((left, top, left + big_w, top + big_h))
    subj = None
    if sc.get("_subject") or sc.get("subject"):
        subj = Image.open(sc.get("_subject") or sc["subject"]).convert("RGBA")
        if _is_opaque(subj):
            subj = _cut_subject(subj)
        if subj is not None:
            box = sc.get("subject_box") or [0.5, 0.3, 0.45]
            tw = max(40, int(W * box[2]))
            subj = subj.resize((tw, max(1, int(subj.height * tw / subj.width))),
                               Image.LANCZOS)
    _PREP[key] = (bg, subj)
    return bg, subj


def _scrim_layer(W, H):
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    top = np.clip((0.52 - yy) / 0.52, 0, 1) ** 1.1 * 205
    bot = np.clip((yy - 0.62) / 0.38, 0, 1) ** 1.1 * 215
    shade = np.zeros((H, W, 4), np.float32)
    shade[..., 3] = np.maximum(top, bot)
    return Image.fromarray(shade.astype(np.uint8))


def _overlay(kind, base, sc, tl, dur, W, H, th, fonts):
    if kind == "none":
        return
    d = ImageDraw.Draw(base)
    k = clamp(tl / max(dur, 0.001))
    accent = tuple(th["accent"]) + (255,)
    accent2 = tuple(th["accent2"]) + (255,)
    box = sc.get("subject_box") or [0.5, 0.3, 0.45]
    cx, cy = W * box[0], H * box[1]
    if kind == "rays":
        # a soft halo that breathes, not drawn lines: lines over a photo read
        # as stray vectors, a glow reads as light
        grow = ease_out(clamp((tl - 0.3) / 1.1))
        if grow > 0:
            pulse = 0.85 + 0.15 * math.sin(tl * 1.6)
            r = W * (0.26 + 0.10 * grow) * pulse
            glow = Image.new("RGBA", (int(r * 2), int(r * 2)), (0, 0, 0, 0))
            gd = ImageDraw.Draw(glow)
            steps = 26
            for i in range(steps, 0, -1):
                f = i / steps
                rad = r * f
                a = int(78 * (1 - f) ** 1.5 * grow)
                if a <= 0:
                    continue
                gd.ellipse([r - rad, r - rad, r + rad, r + rad],
                           fill=tuple(accent2[:3]) + (a,))
            base.alpha_composite(glow, (int(cx - r), int(cy - r)))
    elif kind == "arrows":
        for i in range(3):
            off = (i - 1) * W * 0.16
            grow = ease_out(clamp((tl - 0.5 - i * 0.18) / 0.7))
            if grow <= 0:
                continue
            x = cx + off
            y1 = H * 0.72
            y0 = y1 - (H * 0.26) * grow
            d.line([x, y1, x, y0], fill=accent, width=max(3, int(W * 0.008)))
            ah = W * 0.03
            d.polygon([(x, y0 - ah * 0.9), (x - ah * 0.7, y0 + ah * 0.2),
                       (x + ah * 0.7, y0 + ah * 0.2)], fill=accent)
    elif kind == "tide":
        # a rising water level, drawn as a soft gradient band: hard lines over a
        # photo read as stray vectors, a band reads as water
        base_y = H * 0.66
        amp = H * 0.05
        level = base_y - amp * math.sin(k * math.pi * 2.0)
        band = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        px = band.load()
        for y in range(max(0, int(level)), H):
            f = (y - level) / max(1.0, H - level)
            a = int(96 * min(1.0, f * 6))          # soft edge, solid below
            a = int(a * (1 - 0.35 * f))
            for x in range(0, W, 1):
                px[x, y] = tuple(th["accent2"]) + (a,)
        base.alpha_composite(band)
        for lab, y in (("مد", base_y - amp), ("جزر", base_y + amp)):
            spr = sprite(lab, fonts.get("bold", 34), th["text"], outline=6, spacing=18)
            paste(base, spr, W * 0.13, y, alpha=0.95)


def _photo_scene(cfg, sc, fonts, tl, dur):
    W, H = cfg["size"]
    th = cfg["theme_rgb"]
    bg, subj = _prep_photo(sc, W, H)
    k = clamp(tl / max(dur, 0.001))
    m = sc.get("motion") or {}
    push = 1.0 + float(m.get("push", 0.10)) * k
    panx = float(m.get("panx", 0.0)) * (k - 0.5)
    pany = float(m.get("pany", 0.0)) * (k - 0.5)
    cw, ch = int(bg.width / push), int(bg.height / push)
    ox = int((bg.width - cw) / 2 + panx * cw)
    oy = int((bg.height - ch) / 2 + pany * ch)
    ox = max(0, min(bg.width - cw, ox))
    oy = max(0, min(bg.height - ch, oy))
    base = bg.crop((ox, oy, ox + cw, oy + ch)).resize((W, H), Image.BILINEAR).convert("RGBA")
    base.alpha_composite(_scrim_layer(W, H))
    if subj is not None:
        box = sc.get("subject_box") or [0.5, 0.3, 0.45]
        cx = W * box[0] + panx * W * 0.5
        cy = H * box[1] + pany * H * 0.5 + math.sin(tl * 0.8) * H * 0.008
        paste(base, subj, cx, cy)
    _overlay(sc.get("overlay", "none"), base, sc, tl, dur, W, H, th, fonts)

    def enter(delay=0.0, dur_in=0.5):
        return ease_out((tl - delay) / dur_in)

    out = leave(tl, dur)
    if sc["kicker"]:
        e = enter(0.05) * out
        _rule(base, W / 2, H * 0.115 - (1 - out) * H * 0.02, 90 * e, th["accent"],
              max(1, int(3 * e)))
        spr = fit_sprite(sc["kicker"], fonts, "bold", 40, W * 0.6, th["accent"],
                         outline=0, spacing=24, min_size=26)
        paste(base, spr, W / 2, H * 0.145 - (1 - out) * H * 0.02, alpha=e,
              scale=0.96 + 0.04 * e)
    latin_y = H * 0.345
    if sc["headline"]:
        e = enter(0.15)
        spr = fit_sprite(sc["headline"], fonts, "headline", 78, W * 0.84, th["text"],
                         outline=9, spacing=22)
        hy = H * 0.235 - (1 - out) * H * 0.03
        paste(base, spr, W / 2, hy, alpha=e * out,
              scale=overshoot(e) if e < 1 else 1.0)
        # the English line sits under the headline block, not at a fixed height,
        # so a two-line headline can never run into it
        latin_y = max(H * 0.345, hy + spr.height / 2 + H * 0.03)
    if sc["latin"]:
        e = enter(0.3)
        # a photo sky can be almost white, so the line carries its own shadow:
        # drawn once dark and slightly offset, then the light line on top
        spr = fit_sprite(sc["latin"], fonts, "regular", 34, W * 0.78, th["text"],
                         outline=0, spacing=26, min_size=24)
        sh = fit_sprite(sc["latin"], fonts, "regular", 34, W * 0.78, (12, 14, 18),
                        outline=0, spacing=26, min_size=24)
        ly = latin_y - (1 - out) * H * 0.025
        paste(base, sh, W / 2 + max(1, int(W * 0.004)),
              ly + max(1, int(H * 0.003)), alpha=e * 0.55 * out)
        paste(base, spr, W / 2, ly, alpha=e * 0.96 * out)
    return base


def _rule(base, cx, cy, half, color, width):
    if half < 2 or width < 1:
        return
    d = ImageDraw.Draw(base)
    d.rectangle([cx - half, cy - width / 2, cx + half, cy + width / 2],
                fill=tuple(color) + (230,))


def _dot(base, cx, cy, r, color):
    if r < 1:
        return
    d = ImageDraw.Draw(base)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=tuple(color) + (235,))


def _photo_layer(cfg, sc, base, tl, dur):
    W, H = cfg["size"]
    path = sc.get("_asset") or sc.get("asset")
    img = Image.open(path).convert("RGB")
    z = 1.04 + 0.08 * (tl / max(dur, 0.1))
    tw, th_ = int(W * z), int(H * z)
    s = max(tw / img.width, th_ / img.height)
    img = img.resize((max(1, int(img.width * s)), max(1, int(img.height * s))), Image.LANCZOS)
    left = (img.width - W) // 2
    top = int((img.height - H) * (0.35 + 0.3 * (tl / max(dur, 0.1))))
    top = max(0, min(img.height - H, top))
    img = img.crop((left, top, left + W, top + H))
    photo = Image.fromarray(np.asarray(img)).convert("RGBA")
    # scrims so the type stays readable over any photo
    shade = np.zeros((H, W, 4), np.float32)
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    top_a = np.clip((0.55 - yy) / 0.55, 0, 1) ** 1.2 * 150
    bot_a = np.clip((yy - 0.38) / 0.62, 0, 1) ** 1.05 * 250
    shade[..., 3] = np.maximum(top_a, bot_a)
    photo.alpha_composite(Image.fromarray(shade.astype(np.uint8)), (0, 0))
    return photo


# ---------------------------------------------------------------- main
def render(cfg, timing, out, start=0, end=None, crf=None):
    W, H = cfg["size"]
    fps = cfg["fps"]
    total = timing["total"]
    frames = int(round(total * fps))
    end = frames if end is None else min(int(end), frames)
    trans = cfg["render"]["transition"]
    backdrop = Backdrop(cfg)
    fonts = Fonts(cfg)
    scenes = timing["scenes"]
    # the timing cache is older than the config, so the picture and the camera
    # always come from the config: a stale diagram name used to render the
    # wrong scene for a whole beat
    for i, sc in enumerate(scenes):
        csc = cfg["scenes"][i] if i < len(cfg["scenes"]) else {}
        for key in ("diagram", "motion"):
            if csc.get(key):
                sc[key] = csc[key]

    def scene_at(t):
        for i, sc in enumerate(scenes):
            end = sc["start"] + (scenes[i + 1]["start"] - sc["start"] if i + 1 < len(scenes) else total - sc["start"])
            if sc["start"] <= t < end:
                return i, t - sc["start"], end - sc["start"]
        return len(scenes) - 1, max(0.0, t - scenes[-1]["start"]), total - scenes[-1]["start"]

    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
           "-c:v", "libx264", "-preset", cfg["render"]["preset"],
           "-crf", str(crf if crf is not None else cfg["render"]["crf"] + 2),
           "-pix_fmt", "yuv420p",
           "-movflags", "+faststart", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for n in range(start, end):
            t = n / fps
            i, tl, dur = scene_at(t)
            img = scene_image(cfg, backdrop, fonts, scenes[i], tl, dur, i)
            if i + 1 < len(scenes):
                nxt = scenes[i + 1]["start"]
                if trans > 0 and nxt - trans / 2 <= t < nxt + trans / 2:
                    k = (t - (nxt - trans / 2)) / trans
                    dip = math.sin(math.pi * clamp(k)) ** 0.7
                    # the incoming beat is sampled a little ahead of its first
                    # frame: at tl=0 nothing is drawn yet, so a plain crossfade
                    # would land on an empty cream frame and flash
                    j, tl2, dur2 = scene_at(min(nxt + 0.001, total - 0.001))
                    img2 = scene_image(cfg, backdrop, fonts, scenes[j],
                                       min(tl2 + trans * 0.55, dur2), dur2, j)
                    # a straight crossfade, no dip to a dark frame
                    img = Image.blend(img, img2, ease_in_out(k))
            proc.stdin.write(img.convert("RGB").tobytes())
            if n % max(1, (end - start) // 5) == 0:
                print(f"  frame {n}/{frames}", flush=True)
    finally:
        proc.stdin.close()
        proc.wait()
    if proc.returncode != 0:
        raise SystemExit("ffmpeg failed while rendering frames")
    print(f"[render] frames {start}-{end} of {frames}, {total:.2f}s -> {out}", flush=True)
    return out


def run(cfg, timing):
    p = paths(cfg)
    os.makedirs(p["build"], exist_ok=True)
    return render(cfg, timing, p["video"])
