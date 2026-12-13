"""The cover: one 1080x1920 PNG per short, drawn with primitives only.

A cover is not a frame from the video. It has one job: at grid size, on a
phone, a stranger reads it in under a second. So: one short headline in the
biggest type that still fits, on the same cream plate and yellow marker as the
video's cards, over one drawing that fills the frame.

The drawing itself lives in cover_art.py, which carries the three directions
(under / deep / hands). `cover.art` picks the one written to cover.png;
`cover.variants` writes the others next to it as cover-<name>.png so a person
can choose.
"""
import os

from PIL import Image, ImageDraw, ImageFilter

from . import cover_art, paint
from .vector import CARD, INK, YELLOW, font, poly, rr


def _fit(draw, text, fonts_dir, size, max_w, min_ratio=0.55):
    """The largest size at or below `size` that fits `max_w`."""
    f = font(fonts_dir, size)
    while size > int(size * min_ratio):
        box = draw.textbbox((0, 0), text, font=f)
        if box[2] - box[0] <= max_w:
            break
        size -= max(1, int(size * 0.03))
        f = font(fonts_dir, size)
    return f


def headline_for(cfg):
    """(big line, small line above it) for the cover.

    The config can name both. Otherwise the topic becomes the big line, which
    is the one sentence every topic run already carries.
    """
    cover = cfg.get("cover") or {}
    big = (cover.get("headline") or "").strip()
    small = (cover.get("kicker") or "").strip()
    if big:
        return big, small
    topic = (cfg.get("topic") or "").strip()
    if topic:
        return topic, small
    scenes = cfg.get("scenes") or []
    if scenes:
        cards = scenes[0].get("cards") or []
        if cards:
            return cards[0].get("text", ""), small
    return "بدون عنوان", small


def draw_cover(cfg, big, small="", art="under"):
    W, H = cfg["size"]
    fonts_dir = cfg["fonts_dir"]
    if art in ("surface", "deep"):
        img = (paint.art_surface if art == "surface" else paint.art_deep)(W, H).convert("RGBA")
    else:
        img = cover_art.art_for(art)(W, H).convert("RGBA")
    d = ImageDraw.Draw(img)

    # the headline plate: cream, rounded, with one yellow marker stroke that
    # stays inside the plate and under the big line only
    pad_x, pad_y = int(W * 0.042), int(H * 0.024)
    big_f = _fit(d, big, fonts_dir, int(W * 0.175), W - int(W * 0.22))
    small_f = font(fonts_dir, int(W * 0.052))
    bb = d.textbbox((0, 0), big, font=big_f)
    bw_, bh_ = bb[2] - bb[0], bb[3] - bb[1]
    sb = d.textbbox((0, 0), small, font=small_f) if small else (0, 0, 0, 0)
    sw_, sh_ = sb[2] - sb[0], sb[3] - sb[1]
    gap = int(H * 0.012) if small else 0
    plate_w = min(W - int(W * 0.06), max(bw_, sw_) + pad_x * 2)
    plate_h = bh_ + sh_ + gap + pad_y * 2 + int(bh_ * 0.16)
    x0 = (W - plate_w) / 2
    y0 = H * (0.055 if art != "deep" else 0.955) - (0 if art != "deep" else plate_h)
    # a soft shadow so the plate sits in the scene instead of on top of it
    sh_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh_layer)
    rr(sd, [x0 + W * 0.006, y0 + H * 0.010, x0 + plate_w + W * 0.006, y0 + plate_h + H * 0.010],
       int(W * 0.028), fill=(6, 18, 26, 150))
    sh_layer = sh_layer.filter(ImageFilter.GaussianBlur(W * 0.020))
    img.alpha_composite(sh_layer)
    d = ImageDraw.Draw(img)
    rr(d, [x0, y0, x0 + plate_w, y0 + plate_h], int(W * 0.028),
       fill=CARD + (252,), outline=(196, 176, 148, 255), width=3)
    ty = y0 + pad_y - bb[1]
    if small:
        d.text((x0 + (plate_w - sw_) / 2 - sb[0], ty), small, font=small_f,
               fill=(107, 74, 50, 255))
        ty += sh_ + gap
    tx = x0 + (plate_w - bw_) / 2 - bb[0]
    sx = max(x0 + pad_x * 0.35, tx + bb[0] - W * 0.012)
    ex = min(x0 + plate_w - pad_x * 0.35, tx + bb[2] + W * 0.012)
    sy = ty + bh_ * 0.74
    sh = bh_ * 0.28
    skew = int(W * 0.008)
    poly(d, [(sx, sy + sh), (sx + skew, sy),
             (ex + skew, sy + 3), (ex, sy + sh + 3)], YELLOW + (242,))
    d.text((tx, ty), big, font=big_f, fill=INK)
    return img.convert("RGB")


def run(cfg):
    p = cfg["build"]
    os.makedirs(p, exist_ok=True)
    cover = cfg.get("cover") or {}
    big, small = headline_for(cfg)
    art = cover.get("art") or "under"
    out = os.path.join(p, "cover.png")
    draw_cover(cfg, big, small, art=art).save(out, optimize=True)
    print(f"  cover: {out} [{art}] ({big}{' / ' + small if small else ''})")
    for name in cover.get("variants") or []:
        alt = os.path.join(p, f"cover-{name}.png")
        draw_cover(cfg, big, small, art=name).save(alt, optimize=True)
        print(f"  cover variant: {alt} [{name}]")
    return out
