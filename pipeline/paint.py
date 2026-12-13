"""Painterly cover art, drawn in code but shaded like a photograph.

The old art was flat vector silhouettes: one colour, hard edges, no light.
This builds the same three-part scene (bright air, waterline, dark depth) as
layered passes instead: a graded background, procedural caustics, volumetric
shafts, a figure mask that carries its own volume (rim light, inner glow,
body gradient), soft particulate, bloom, grain and a vignette. Everything is
numpy plus Pillow blurs, so it stays dependency-free and renders in a second.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SS = 2  # supersample factor for the figure mask


# ---------------------------------------------------------------- helpers
def clip01(a):
    return np.clip(a, 0.0, 1.0)


def blur(a, r):
    single = a.ndim == 2
    if single:
        a = a[..., None]
    out = []
    for i in range(a.shape[2]):
        ch = Image.fromarray((clip01(a[..., i]) * 255).astype(np.uint8))
        ch = ch.filter(ImageFilter.GaussianBlur(r))
        out.append(np.asarray(ch, dtype=np.float32) / 255.0)
    res = np.stack(out, -1)
    return res[..., 0] if single else res


def vgrad(h, w, stops):
    ys = np.linspace(0.0, 1.0, h, dtype=np.float32)
    pos = np.array([s[0] for s in stops], dtype=np.float32)
    cols = np.array([s[1] for s in stops], dtype=np.float32)
    col = np.zeros((h, 3), np.float32)
    for c in range(3):
        col[:, c] = np.interp(ys, pos, cols[:, c])
    return np.repeat(col[:, None, :], w, axis=1)


def grid(h, w):
    yy, xx = np.mgrid[0:h, 0:w]
    return yy.astype(np.float32), xx.astype(np.float32)


def radial(h, w, cx, cy, rx, ry, power=2.0):
    yy, xx = grid(h, w)
    d = np.sqrt(((xx - cx) / max(rx, 1)) ** 2 + ((yy - cy) / max(ry, 1)) ** 2)
    return clip01(1.0 - d) ** power


def smooth_noise(h, w, scale, seed):
    rng = np.random.default_rng(seed)
    sh, sw = max(2, int(h / scale)), max(2, int(w / scale))
    small = rng.random((sh, sw)).astype(np.float32)
    im = Image.fromarray((small * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
    return np.asarray(im, dtype=np.float32) / 255.0


def caustic_map(h, w, seed=3, scale=34):
    """Dappled light: broad soft pools, not a repeating tile."""
    a = smooth_noise(h, w, scale * 2.4, seed)
    b = smooth_noise(h, w, scale, seed + 11)
    v = clip01(a * 0.75 + b * 0.45 - 0.35) ** 1.5
    return blur(v, max(2.0, w * 0.006))


def shafts(h, w, top_y, seed=5, n=7, strength=1.0):
    """Soft light beams fanning down from the surface."""
    layer = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(layer)
    rng = np.random.default_rng(seed)
    for i in range(n):
        x = w * (0.08 + 0.84 * (i + rng.random() * 0.6) / n)
        spread = w * (0.05 + 0.05 * rng.random())
        lean = w * (rng.random() - 0.5) * 0.30
        d.polygon([(x - spread * 0.35, top_y), (x + spread * 0.35, top_y),
                   (x + lean + spread * 1.9, h), (x + lean - spread * 1.9, h)],
                  fill=int(120 * strength))
    arr = np.asarray(layer.filter(ImageFilter.GaussianBlur(w * 0.035)), np.float32) / 255.0
    return arr


def surface_band(h, w, y, thickness, wobble=1.0, seed=9):
    """A wavy bright line with a glow, plus ripple rings around a point."""
    layer = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(layer)
    rng = np.random.default_rng(seed)
    ph = rng.random(4) * 6.28
    for k in range(3):
        pts = []
        for i in range(0, w + 1, 4):
            u = i / w
            yy = y + math.sin(u * 6.0 + ph[0] + k) * thickness * 0.9 * wobble \
                + math.sin(u * 15.0 + ph[1] + k * 2) * thickness * 0.45 * wobble
            pts.append((i, yy + k * thickness * 1.5))
        d.line(pts, fill=int(230 - k * 70), width=max(2, int(thickness * 0.35)))
    return np.asarray(layer, np.float32) / 255.0


def ripples(h, w, cx, cy, seed=13, n=5, strength=1.0):
    layer = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(layer)
    rng = np.random.default_rng(seed)
    for i in range(n):
        rx = w * (0.10 + 0.085 * i + rng.random() * 0.02)
        ry = rx * (0.13 + 0.03 * rng.random())
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry],
                  outline=int((150 - i * 22) * strength), width=max(2, int(w * 0.004)))
    return np.asarray(layer.filter(ImageFilter.GaussianBlur(w * 0.0025)), np.float32) / 255.0


def bubbles(h, w, items, seed=17):
    """Each bubble: dark ring, bright rim, one specular dot, softened by depth."""
    out = np.zeros((h, w, 3), np.float32)
    for (x, y, r, soft) in items:
        lay = Image.new("L", (int(r * 6), int(r * 6)), 0)
        d = ImageDraw.Draw(lay)
        c = lay.size[0] / 2
        d.ellipse([c - r, c - r, c + r, c + r], outline=255, width=max(1, int(r * 0.22)))
        d.ellipse([c - r * 0.42, c - r * 0.48, c - r * 0.05, c - r * 0.14], fill=235)
        arr = np.asarray(lay.filter(ImageFilter.GaussianBlur(soft)), np.float32) / 255.0
        x0, y0 = int(x - lay.size[0] / 2), int(y - lay.size[1] / 2)
        for ch, val in enumerate((0.92, 0.98, 1.0)):
            out[max(0, y0):y0 + arr.shape[0], max(0, x0):x0 + arr.shape[1], ch] += arr * val
    return clip01(out)


def finish(rgb, grain=0.012, bloom=0.45, vig=0.55, seed=23):
    """Bloom, grain and a vignette: the three things that stop it looking flat."""
    bright = clip01(rgb - 0.72) * 3.0
    rgb = clip01(rgb + blur(bright, 22) * bloom)
    h, w = rgb.shape[:2]
    v = 1.0 - vig * radial(h, w, w / 2, h * 0.45, w * 0.95, h * 0.78, power=1.5)
    rgb = rgb * v[..., None]
    rng = np.random.default_rng(seed)
    rgb = clip01(rgb + (rng.random((h, w, 1)).astype(np.float32) - 0.5) * grain)
    return Image.fromarray((rgb * 255).astype(np.uint8))


# ----------------------------------------------------------------- figure
def _capsule(d, a, b, wa, wb):
    """A tapered limb: two round caps joined by a quad."""
    (x1, y1), (x2, y2) = a, b
    dx, dy = x2 - x1, y2 - y1
    ln = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / ln, dx / ln
    d.polygon([(x1 + nx * wa, y1 + ny * wa), (x2 + nx * wb, y2 + ny * wb),
               (x2 - nx * wb, y2 - ny * wb), (x1 - nx * wa, y1 - ny * wa)],
              fill=255)
    for (x, y, r) in ((x1, y1, wa), (x2, y2, wb)):
        d.ellipse([x - r, y - r, x + r, y + r], fill=255)


def _hand(d, wrist, ang, size, spread=1.0):
    """A hand that reads as a hand: palm plus four fingers and a thumb."""
    x, y = wrist
    palm = size * 0.62
    ca, sa = math.cos(ang), math.sin(ang)
    for i in range(4):
        a = ang + (i - 1.5) * 0.20 * spread
        ln = size * (1.55 - abs(i - 1.5) * 0.16)
        ex, ey = x + math.cos(a) * ln, y + math.sin(a) * ln
        _capsule(d, (x + math.cos(a) * palm * 0.5, y + math.sin(a) * palm * 0.5),
                 (ex, ey), size * 0.16, size * 0.13)
    a = ang + 1.05 * spread
    _capsule(d, (x, y), (x + math.cos(a) * size * 0.95, y + math.sin(a) * size * 0.95),
             size * 0.19, size * 0.15)


def figure_mask(W, H, pose="reach", cx=0.5, head_y=0.30, scale=1.0, bottom=None, tilt=0.0):
    """A body silhouette that reads as a person: hair, shoulders, tapered
    torso, jointed arms, legs that leave the frame instead of a slab edge."""
    w, h = W * SS, H * SS
    im = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(im)
    s = W * SS * scale
    hx, hy = cx * w, head_y * h
    hr = s * 0.058

    # hair: a mass that floats a little above and around the skull
    d.ellipse([hx - hr * 1.12, hy - hr * 1.30, hx + hr * 1.12, hy + hr * 0.58], fill=255)
    d.ellipse([hx - hr * 0.94, hy - hr * 0.96, hx + hr * 0.94, hy + hr * 1.14], fill=255)
    _capsule(d, (hx, hy + hr * 0.92), (hx, hy + hr * 1.70), hr * 0.44, hr * 0.50)

    sy = hy + hr * 1.62
    shw = s * 0.142
    d.polygon([(hx - shw, sy + s * 0.006), (hx + shw, sy + s * 0.006),
               (hx + shw * 0.96, sy + s * 0.105), (hx + shw * 0.66, sy + s * 0.265),
               (hx + shw * 0.79, sy + s * 0.405), (hx + shw * 0.70, sy + s * 0.455),
               (hx - shw * 0.70, sy + s * 0.455), (hx - shw * 0.79, sy + s * 0.405),
               (hx - shw * 0.66, sy + s * 0.265), (hx - shw * 0.96, sy + s * 0.105)],
              fill=255)
    d.ellipse([hx - shw, sy - s * 0.016, hx + shw, sy + s * 0.042], fill=255)
    # legs, so the body does not end in a rectangle
    for sgn in (-1, 1):
        _capsule(d, (hx + sgn * shw * 0.44, sy + s * 0.38),
                 (hx + sgn * shw * 0.66, sy + s * 0.95), shw * 0.27, shw * 0.20)

    if pose == "reach":
        joints = [(-1, (hx - shw * 0.90, sy + s * 0.010), (hx - s * 0.192, sy - s * 0.128), (hx - s * 0.172, sy - s * 0.292), -1.44),
                  (1, (hx + shw * 0.90, sy + s * 0.010), (hx + s * 0.196, sy - s * 0.124), (hx + s * 0.178, sy - s * 0.290), -1.70)]
    else:
        joints = [(-1, (hx - shw * 0.90, sy + s * 0.010), (hx - s * 0.238, sy + s * 0.062), (hx - s * 0.318, sy - s * 0.048), -1.15),
                  (1, (hx + shw * 0.90, sy + s * 0.010), (hx + s * 0.242, sy + s * 0.066), (hx + s * 0.322, sy - s * 0.044), -2.00)]
    for (_, a, b, c, ang) in joints:
        _capsule(d, a, b, s * 0.044, s * 0.036)
        _capsule(d, b, c, s * 0.036, s * 0.028)
        _hand(d, c, ang, s * 0.050)

    small = im.resize((W, H), Image.LANCZOS)
    if tilt:
        small = small.rotate(tilt, resample=Image.BICUBIC, center=(cx * W, head_y * H))
    return np.asarray(small, np.float32) / 255.0


def shade_figure(mask, light_y=0.0, warm=(1.0, 0.88, 0.70), base=(0.055, 0.095, 0.150)):
    """Give the silhouette volume: body gradient, inner glow, rim light."""
    h, w = mask.shape
    edge = mask * blur(1.0 - mask, w * 0.006)
    rim_dir = radial(h, w, w * 0.5, light_y * h, w * 0.62, h * 0.55, power=1.2)
    body = np.zeros((h, w, 3), np.float32) + np.array(base, np.float32)
    body = body * (0.55 + 0.9 * vgrad(h, w, [(0.0, (1.0, 1.0, 1.0)), (1.0, (0.45, 0.45, 0.45))]))
    body += np.array(warm, np.float32) * (edge * (0.30 + 1.10 * rim_dir))[..., None]
    body *= (0.72 + 0.55 * rim_dir)[..., None]
    body += np.array((0.10, 0.14, 0.18), np.float32) * (blur(mask, w * 0.02) * 0.5)[..., None]
    return clip01(body)


def compose(mask, fig_rgb, bg):
    m = mask[..., None]
    return clip01(bg * (1.0 - m) + fig_rgb * m)


# ------------------------------------------------------------- directions
def art_surface(W, H):
    """Head just under the surface, arms reaching up into the light."""
    surf = int(H * 0.395)
    bg = vgrad(H, W, [(0.0, (1.00, 0.965, 0.885)), (0.30, (0.99, 0.915, 0.760)),
                      (0.395, (0.62, 0.86, 0.85)), (0.42, (0.16, 0.60, 0.64)),
                      (0.70, (0.045, 0.24, 0.34)), (1.0, (0.010, 0.055, 0.105))])
    below = (np.arange(H)[:, None] > surf).astype(np.float32)
    # light net in the water, strongest just under the surface
    caus = caustic_map(H, W, seed=4, scale=30) * below * \
        clip01(1.0 - (np.arange(H)[:, None] - surf) / (H * 0.42))[..., 0][..., None] if False else None
    yy = np.arange(H, dtype=np.float32)[:, None]
    fall = clip01(1.0 - (yy - surf) / (H * 0.40))
    caus = caustic_map(H, W, seed=4, scale=62) * below * fall ** 1.6
    bg = bg + np.array((0.60, 0.94, 0.96), np.float32) * (caus * 0.26)[..., None]

    shaft = shafts(H, W, surf, seed=6, n=8, strength=1.0) * below * (0.35 + 0.65 * fall)
    bg = bg + np.array((0.85, 0.95, 1.0), np.float32) * (shaft * 0.55)[..., None]

    mask = figure_mask(W, H, pose="reach", cx=0.485, head_y=0.462, scale=0.94, tilt=3.0)
    fig = shade_figure(mask, light_y=0.18)
    img = compose(mask, fig, bg)

    # the waterline sits over the figure: it is what makes the head "under"
    band = surface_band(H, W, surf, H * 0.010, wobble=1.0, seed=11)
    ring = ripples(H, W, W * 0.5, surf, seed=15, n=4, strength=0.9)
    img = clip01(img + np.array((0.98, 0.99, 1.0), np.float32) * (band * 0.85)[..., None])
    img = clip01(img + np.array((0.85, 0.96, 1.0), np.float32) * (ring * 0.35)[..., None])

    rng = np.random.default_rng(21)
    items = [(W * (0.5 + (rng.random() - 0.5) * 0.34), H * (0.47 + rng.random() * 0.30),
              W * (0.004 + rng.random() * 0.009), W * 0.0035) for _ in range(16)]
    img = clip01(img + bubbles(H, W, items) * 0.85)

    # sink the bottom into the dark so the body has no end
    yy2 = np.arange(H, dtype=np.float32)[:, None]
    veil = clip01((yy2 - H * 0.62) / (H * 0.38)) ** 1.5 * 0.85
    img = img * (1.0 - veil[..., None]) + np.array((0.010, 0.055, 0.105), np.float32) * veil[..., None]
    return finish(img, grain=0.014, bloom=0.55, vig=0.42)


def art_deep(W, H):
    """From the deep, looking up: a bright window of surface, a body above you."""
    bg = vgrad(H, W, [(0.0, (0.02, 0.10, 0.17)), (0.35, (0.03, 0.16, 0.24)),
                      (0.70, (0.012, 0.07, 0.12)), (1.0, (0.004, 0.025, 0.05))])
    # the surface seen from below: a soft blown-out disc with ripple structure
    win = radial(H, W, W * 0.5, H * 0.250, W * 0.66, H * 0.180, power=1.0)
    core = radial(H, W, W * 0.5, H * 0.240, W * 0.34, H * 0.085, power=0.8)
    ridge = caustic_map(H, W, seed=44, scale=17)
    bright = clip01(win * (0.62 + 0.55 * ridge) + core * 0.55)
    bg = bg + np.array((1.0, 0.99, 0.955), np.float32) * (blur(bright, W * 0.012) * 2.35)[..., None]
    bg = bg - np.array((0.16, 0.20, 0.22), np.float32) * (clip01(1.0 - win) * radial(H, W, W * 0.5, H * 0.25, W * 0.85, H * 0.26, 2.2) * 0.35)[..., None]
    bg = bg + np.array((0.80, 0.94, 1.0), np.float32) * (radial(H, W, W * 0.5, H * 0.255, W * 0.90, H * 0.40, 1.8) * 0.22)[..., None]

    shaft = shafts(H, W, H * 0.26, seed=8, n=12, strength=1.0)
    bg = bg + np.array((0.92, 0.98, 1.0), np.float32) * (shaft * 0.55)[..., None]

    mask = figure_mask(W, H, pose="spread", cx=0.505, head_y=0.505, scale=0.88, tilt=-4.0)
    fig = shade_figure(mask, light_y=0.22, base=(0.035, 0.065, 0.105))
    img = compose(mask, fig, bg)

    # the lower body dissolves into the deep instead of ending on an edge
    yy = np.arange(H, dtype=np.float32)[:, None]
    soft = clip01((yy - H * 0.60) / (H * 0.20))
    blurred = blur(img, W * 0.012)
    img = img * (1.0 - soft[..., None] * 0.85) + blurred * (soft[..., None] * 0.85)
    veil = clip01((yy - H * 0.66) / (H * 0.34)) ** 1.4 * 0.90
    img = img * (1.0 - veil[..., None]) + np.array((0.004, 0.030, 0.058), np.float32) * veil[..., None]

    rng = np.random.default_rng(31)
    items = [(W * (0.5 + (rng.random() - 0.5) * 0.7), H * (0.34 + rng.random() * 0.55),
              W * (0.003 + rng.random() * 0.011), W * 0.004) for _ in range(26)]
    img = clip01(img + bubbles(H, W, items) * 0.8)
    return finish(img, grain=0.016, bloom=0.50, vig=0.30)
