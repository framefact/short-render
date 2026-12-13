"""The drawing layer, rebuilt: painted water plus a lit, solid figure.

Every scene is the same painted underwater world, and the hero is a body drawn
as real paths (hair, head, neck, shoulders, tapered torso, hips, jointed arms
with fingers, legs). Skia fills the paths at half resolution, then numpy shades
them the way a photograph is lit: a body gradient, an inner rim where the
surface light catches the edge, a warm sheen on the lit side, interior glow for
the organ the narration is on, a contact shadow and grain.

Half resolution for the picture (it is all soft light), full resolution for the
Arabic card, so a 4K frame stays cheap enough to render per frame.
"""
import math

import numpy as np
import skia
from PIL import Image

from . import paint as P
from .vector import card

# ------------------------------------------------------------------ palette
DEEP0 = (0.004, 0.018, 0.034)
DEEP1 = (0.016, 0.080, 0.115)
MID = (0.045, 0.190, 0.230)
SHALLOW = (0.120, 0.420, 0.460)
TEAL = (0.480, 0.880, 0.900)
WARM = (1.000, 0.940, 0.800)
BODY_TOP = (0.560, 0.600, 0.560)
BODY_BOT = (0.030, 0.075, 0.100)
RIM_COL = (1.000, 0.870, 0.660)
HEART_C = (1.00, 0.45, 0.32)
BRAIN_C = (0.70, 0.88, 1.00)
OXY_C = (1.00, 0.72, 0.35)


def c(rgb, a=1.0):
    if isinstance(rgb, int):
        return rgb
    if len(rgb) == 4:
        return skia.Color4f(*rgb).toColor()
    return skia.Color4f(rgb[0], rgb[1], rgb[2], a).toColor()


def _paint(color=(1, 1, 1), a=1.0, blur=0.0, style=None, width=0.0, shader=None):
    p = skia.Paint(AntiAlias=True)
    if shader is not None:
        p.setShader(shader)
    if style is not None:
        p.setStyle(style)
    if width:
        p.setStrokeWidth(width)
        p.setStrokeCap(skia.Paint.kRound_Cap)
        p.setStrokeJoin(skia.Paint.kRound_Join)
    if color is not None:
        p.setColor(c(color, a))
    if blur:
        p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    return p


def lin(p0, p1, colors):
    return skia.GradientShader.MakeLinear([skia.Point(*p0), skia.Point(*p1)],
                                          [c(x) for x in colors])


def rad(cx, cy, r, colors):
    return skia.GradientShader.MakeRadial(skia.Point(cx, cy), r, [c(x) for x in colors])


# ------------------------------------------------------------------- shapes
def figure_path(W, H, pose="reach", cx=0.5, head_y=0.30, scale=1.0, tilt=0.0):
    s = W * scale
    hx, hy = cx * W, head_y * H
    hr = s * 0.056
    p = skia.Path()

    strokes = []

    def cap(x1, y1, x2, y2, r1, r2):
        strokes.append(((x1, y1), (x2, y2), (r1 + r2)))

    p.addOval(skia.Rect.MakeLTRB(hx - hr * 1.14, hy - hr * 1.34, hx + hr * 1.14, hy + hr * 0.58))
    p.addOval(skia.Rect.MakeLTRB(hx - hr * 0.92, hy - hr * 0.94, hx + hr * 0.92, hy + hr * 1.12))
    cap(hx, hy + hr * 0.78, hx, hy + hr * 1.50, hr * 0.50, hr * 0.58)
    sy = hy + hr * 1.60
    shw = s * 0.140
    p.moveTo(hx - shw, sy + s * 0.004)
    p.lineTo(hx + shw, sy + s * 0.004)
    p.lineTo(hx + shw * 0.96, sy + s * 0.100)
    p.cubicTo(hx + shw * 0.92, sy + s * 0.170, hx + shw * 0.64, sy + s * 0.200, hx + shw * 0.66, sy + s * 0.262)
    p.cubicTo(hx + shw * 0.74, sy + s * 0.320, hx + shw * 0.80, sy + s * 0.360, hx + shw * 0.78, sy + s * 0.410)
    p.lineTo(hx + shw * 0.66, sy + s * 0.452)
    p.lineTo(hx - shw * 0.66, sy + s * 0.452)
    p.lineTo(hx - shw * 0.78, sy + s * 0.410)
    p.cubicTo(hx - shw * 0.80, sy + s * 0.360, hx - shw * 0.74, sy + s * 0.320, hx - shw * 0.66, sy + s * 0.262)
    p.cubicTo(hx - shw * 0.64, sy + s * 0.200, hx - shw * 0.92, sy + s * 0.170, hx - shw * 0.96, sy + s * 0.100)
    p.close()
    p.addOval(skia.Rect.MakeLTRB(hx - shw, sy - s * 0.014, hx + shw, sy + s * 0.040))
    cap(hx - shw * 0.40, sy + s * 0.36, hx - shw * 0.58, sy + s * 1.00, shw * 0.50, shw * 0.36)
    cap(hx + shw * 0.40, sy + s * 0.36, hx + shw * 0.58, sy + s * 1.00, shw * 0.50, shw * 0.36)

    if pose == "reach":
        arms = [((hx - shw * 0.90, sy + s * 0.008), (hx - s * 0.190, sy - s * 0.130), (hx - s * 0.170, sy - s * 0.296), -1.44),
                ((hx + shw * 0.90, sy + s * 0.008), (hx + s * 0.194, sy - s * 0.126), (hx + s * 0.176, sy - s * 0.294), -1.70)]
    elif pose == "spread":
        arms = [((hx - shw * 0.90, sy + s * 0.008), (hx - s * 0.238, sy + s * 0.062), (hx - s * 0.318, sy - s * 0.048), -1.15),
                ((hx + shw * 0.90, sy + s * 0.008), (hx + s * 0.242, sy + s * 0.066), (hx + s * 0.322, sy - s * 0.044), -2.00)]
    else:
        arms = [((hx - shw * 0.90, sy + s * 0.008), (hx - s * 0.176, sy + s * 0.150), (hx - s * 0.148, sy + s * 0.308), 1.60),
                ((hx + shw * 0.90, sy + s * 0.008), (hx + s * 0.178, sy + s * 0.152), (hx + s * 0.150, sy + s * 0.310), 1.54)]
    for (a, b, cc, ang) in arms:
        cap(a[0], a[1], b[0], b[1], s * 0.042, s * 0.034)
        cap(b[0], b[1], cc[0], cc[1], s * 0.034, s * 0.027)
        palm = s * 0.030
        for i in range(4):
            aa = ang + (i - 1.5) * 0.19
            ln = s * 0.068 * (1.0 - abs(i - 1.5) * 0.10)
            cap(cc[0] + math.cos(aa) * palm, cc[1] + math.sin(aa) * palm,
                cc[0] + math.cos(aa) * (palm + ln), cc[1] + math.sin(aa) * (palm + ln),
                s * 0.0074, s * 0.0060)
        aa = ang + 1.05
        cap(cc[0], cc[1], cc[0] + math.cos(aa) * s * 0.046, cc[1] + math.sin(aa) * s * 0.046,
            s * 0.0086, s * 0.0070)
    if tilt:
        m = skia.Matrix()
        m.setRotate(tilt, hx, hy)
        p.transform(m)
        strokes = [((m.mapXY(a[0], a[1]).x(), m.mapXY(a[0], a[1]).y()),
                    (m.mapXY(b[0], b[1]).x(), m.mapXY(b[0], b[1]).y()), w) for (a, b, w) in strokes]
    return p, strokes


def path_mask(path, W, H, strokes=()):
    """A path (plus round-capped limb strokes) as a soft alpha mask."""
    surface = skia.Surface(W, H)
    canvas = surface.getCanvas()
    canvas.clear(skia.ColorTRANSPARENT)
    canvas.drawPath(path, _paint((1, 1, 1)))
    for (a, b, w) in strokes:
        canvas.drawLine(a[0], a[1], b[0], b[1],
                        _paint((1, 1, 1), width=w, style=skia.Paint.kStroke_Style))
    arr = surface.makeImageSnapshot().toarray()
    return arr[..., 3].astype(np.float32) / 255.0


# ------------------------------------------------------------------ shading
def shade_mask(mask, top=BODY_TOP, bot=BODY_BOT, rim_col=RIM_COL, rim=1.0,
               light=0.55, texture=0.06, seed=3):
    """Form shading: the silhouette's own gradient gives fake surface normals,
    one key light from the surface above, ambient from the water, a warm rim
    where the light wraps the edge, and skin grain."""
    h, w = mask.shape
    soft = P.blur(mask, max(1.5, w * 0.014))
    gy, gx = np.gradient(soft)
    sc = 1.0 / max(1e-6, w * 0.020)
    nx, ny, nz = -gx * sc, -gy * sc, np.full_like(gx, 0.62)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    nx, ny, nz = nx / ln, ny / ln, nz / ln
    lx, ly, lz = -0.38, -0.80, 0.46
    lam = np.clip(nx * lx + ny * ly + nz * lz, 0.0, 1.0)
    yy = np.arange(h, dtype=np.float32)[:, None] / max(1, h)
    xx = np.arange(w, dtype=np.float32)[None, :] / max(1, w)
    height = P.clip01(0.30 + 0.80 * (1.0 - yy))
    amb = np.array(bot, np.float32)
    key = np.array(top, np.float32)
    body = amb + key * ((lam ** 1.25) * height)[..., None] * (0.30 + 0.85 * light)
    # water bounce on the shadow side, so the dark half is not dead flat
    bounce = P.clip01(1.0 - lam) * (0.35 + 0.65 * yy)
    body = body + np.array((0.02, 0.10, 0.14), np.float32) * bounce[..., None] * 0.9
    # rim: only where the light grazes the edge
    edge = mask * P.blur(1.0 - mask, max(1.5, w * 0.005))
    side = P.clip01(0.35 + 0.9 * (1.0 - yy) - 0.45 * np.abs(xx - 0.42) * 2.0)
    body = body + np.array(rim_col, np.float32) * (edge * rim * side)[..., None] * 0.85
    if texture:
        n = P.smooth_noise(h, w, max(6, w * 0.05), seed) - 0.5
        body = body + n[..., None] * texture * mask[..., None]
    return P.clip01(body), P.clip01(mask)


def _layered(draw_fn, W, H):
    """A coloured overlay drawn with skia, returned as straight rgb + alpha."""
    surface = skia.Surface(W, H)
    canvas = surface.getCanvas()
    canvas.clear(skia.ColorTRANSPARENT)
    draw_fn(canvas)
    a = surface.makeImageSnapshot().toarray().astype(np.float32) / 255.0
    al = a[..., 3:4]
    return P.clip01(a[..., :3] / np.maximum(al, 1e-4)), P.clip01(al)


def _lungs(canvas, W, H, k, oxy=1.0):
    """Airway, bronchi, lungs and ribs: the chest opened up."""
    pale = (0.90, 0.86, 0.76)
    canvas.drawLine(W * 0.5, H * 0.02, W * 0.5, H * 0.27,
                    _paint(pale, 0.95, width=W * 0.030))
    canvas.drawLine(W * 0.5, H * 0.02, W * 0.5, H * 0.27,
                    _paint((1.0, 0.96, 0.88), 0.55, width=W * 0.012))
    for sgn in (-1, 1):
        canvas.drawLine(W * 0.5, H * 0.265, W * (0.5 + sgn * 0.115), H * 0.335,
                        _paint(pale, 0.9, width=W * 0.019))
    for sgn in (-1, 1):
        cx = W * (0.5 + sgn * 0.135)
        rect = skia.Rect.MakeLTRB(cx - W * 0.145, H * 0.30, cx + W * 0.145, H * 0.615)
        sh = rad(cx, H * 0.40, W * 0.24,
                 [c((1.0, 0.78, 0.48), 0.85 * oxy), c((0.85, 0.38, 0.22), 0.45 * oxy),
                  c((0.55, 0.16, 0.10), 0.0)])
        canvas.drawOval(rect, _paint(None, shader=sh))
        canvas.drawOval(rect, _paint((1.0, 0.86, 0.62), 0.35 * oxy, width=W * 0.005))
        for i in range(4):                                   # ribs over the lungs
            ry = H * (0.345 + i * 0.062)
            r = skia.Rect.MakeLTRB(cx - W * 0.20, ry - H * 0.055, cx + W * 0.20, ry + H * 0.055)
            canvas.drawArc(r, 200 if sgn < 0 else 300, 140, False,
                           _paint((0.94, 0.92, 0.86), 0.50, width=W * 0.011))


def _brain(canvas, W, H, k, cx=0.5, cy=0.235, r=0.135):
    """The brain inside the skull, folds and all."""
    for i in range(7):
        a = -2.4 + i * 0.62
        rect = skia.Rect.MakeLTRB(W * cx - W * r * 0.9, H * cy - H * r * 0.55,
                                  W * cx + W * r * 0.9, H * cy + H * r * 0.75)
        canvas.drawArc(rect, math.degrees(a) - 30, 120, False,
                       _paint((0.86, 0.94, 1.0), 0.42, width=W * 0.0075))
    canvas.drawOval(skia.Rect.MakeLTRB(W * cx - W * r * 1.05, H * cy - H * r * 0.85,
                                       W * cx + W * r * 1.05, H * cy + H * r * 0.85),
                    _paint(None, shader=rad(W * cx, H * cy, W * r * 1.1,
                                            [c((0.72, 0.90, 1.0), 0.75), c((0.35, 0.60, 0.85), 0.30),
                                             c((0.20, 0.40, 0.65), 0.0)])))


def glow_inside(mask, rgb, cx, cy, r, color, strength):
    """Interior light: the organ the narration is on, seen through the body."""
    h, w = mask.shape
    g = P.radial(h, w, cx * w, cy * h, r * w, r * w * 1.2, 1.6) * mask * strength
    return P.clip01(rgb + np.array(color, np.float32) * g[..., None])


def composite(bg, rgb, alpha):
    a = alpha[..., None]
    return P.clip01(bg * (1.0 - a) + rgb * a)


# --------------------------------------------------------------- atmosphere
def water_bg(hw, hh, surf=0.26, seed=4, glow=1.0, light=1.0, bubbles_n=14):
    H, W = hh, hw
    yy = np.arange(H, dtype=np.float32)[:, None]
    stops = [(0.0, tuple(v * glow for v in WARM)),
             (max(0.001, surf - 0.02), tuple(v * 0.97 for v in (0.96, 0.99, 0.95))),
             (surf, tuple(v * light for v in SHALLOW)),
             (min(0.98, surf + 0.20), tuple(v * light for v in MID)),
             (0.72, tuple(v * light for v in DEEP1)),
             (1.0, tuple(v * light for v in DEEP0))]
    bg = P.vgrad(H, W, stops)
    below = (yy > surf * H).astype(np.float32)
    fall = P.clip01(1.0 - (yy - surf * H) / (H * 0.36))
    caus = P.caustic_map(H, W, seed=seed, scale=22) * below * fall ** 1.5
    bg = bg + np.array(TEAL, np.float32) * (caus * 0.26)[..., None]
    shaft = P.shafts(H, W, surf * H, seed=seed + 3, n=8, strength=1.0) * below
    bg = bg + np.array((0.86, 0.96, 1.0), np.float32) * (shaft * (0.26 + 0.30 * fall))[..., None]
    band = P.surface_band(H, W, surf * H, H * 0.0045, seed=seed + 5)
    band = P.blur(band, W * 0.0035)
    bg = bg + np.array((0.96, 0.99, 1.0), np.float32) * (band * 0.55)[..., None]
    rng = np.random.default_rng(seed + 17)
    items = [(rng.random() * W, H * (0.30 + rng.random() * 0.66),
              W * (0.0016 + rng.random() * 0.0038), W * 0.0016) for _ in range(bubbles_n)]
    bg = P.clip01(bg + P.bubbles(H, W, items) * 0.65)
    v = 1.0 - 0.42 * P.radial(H, W, W / 2, H * 0.42, W * 0.95, H * 0.80, 1.5)
    return bg * v[..., None]


# --------------------------------------------------------------------- scene
def _rail(canvas, W, H, y, k, alpha=1.0):
    x0, x1 = W * 0.12, W * 0.88
    canvas.drawLine(x0, y * H, x1, y * H,
                    _paint((0.80, 0.94, 1.0), 0.30 * alpha, width=W * 0.0035))
    for i in range(7):
        t = i / 6
        xx = x0 + (x1 - x0) * t
        h = H * (0.020 if i % 2 == 0 else 0.011)
        canvas.drawLine(xx, y * H - h, xx, y * H + h,
                        _paint((0.86, 0.96, 1.0), 0.45 * alpha, width=W * 0.003))
    mx = x0 + (x1 - x0) * min(1.0, max(0.0, k))
    canvas.drawCircle(mx, y * H, W * 0.05, _paint(None, shader=rad(mx, y * H, W * 0.05,
                                                                  [c((1.0, 0.80, 0.45), 0.55), c((1.0, 0.80, 0.45), 0.0)])))
    canvas.drawCircle(mx, y * H, W * 0.012, _paint((1.0, 0.84, 0.42)))
    canvas.drawCircle(mx, y * H, W * 0.005, _paint((1.0, 0.98, 0.92)))


def _gauge(canvas, W, H, cx, cy, r, value):
    rect = skia.Rect.MakeLTRB(cx * W - r * W, cy * H - r * W, cx * W + r * W, cy * H + r * W)
    canvas.drawArc(rect, 150, 240, False, _paint((0.62, 0.86, 0.96), 0.22, width=W * 0.006))
    canvas.drawArc(rect, 150, 240 * max(0.02, value), False,
                   _paint((1.0, 0.78, 0.42), 0.9, width=W * 0.006))
    ang = math.radians(150 + 240 * max(0.02, value))
    canvas.drawLine(cx * W, cy * H, cx * W + math.cos(ang) * r * W * 0.9,
                    cy * H + math.sin(ang) * r * W * 0.9,
                    _paint((1.0, 0.95, 0.88), 0.95, width=W * 0.004))


def _hands(W, H, k, cx=0.5, water=0.46):
    """Only the hands: forearms rising out of the surface, palms and fingers
    above it, ripples where they break through."""
    s = W * 0.60
    hx = cx * W
    wy = water * H
    p = skia.Path()
    strokes = []
    for sgn in (-1, 1):
        wx = hx + sgn * s * 0.20                       # wrist, at the surface
        top = wy - s * 0.30 - 0.02 * H * math.sin(k * 5.0 + sgn)
        strokes.append(((wx, wy + s * 0.42), (wx, top), s * 0.085))
        px, py = wx, top - s * 0.075
        p.addOval(skia.Rect.MakeLTRB(px - s * 0.085, py - s * 0.095,
                                     px + s * 0.085, py + s * 0.085))
        for i in range(4):
            a_ = -1.5708 + sgn * (i - 1.5) * 0.20
            ln = s * 0.20 * (1.0 - abs(i - 1.5) * 0.10)
            strokes.append(((px + math.cos(a_) * s * 0.055, py + math.sin(a_) * s * 0.045),
                            (px + math.cos(a_) * (s * 0.055 + ln), py + math.sin(a_) * (s * 0.045 + ln)),
                            s * 0.036))
        a_ = -1.5708 + sgn * 1.15
        strokes.append(((px, py), (px + math.cos(a_) * s * 0.16, py + math.sin(a_) * s * 0.14),
                        s * 0.040))
    return p, strokes


def _rings(canvas, W, H, cx, wy, k, n=4):
    """Ripple rings where a limb crosses the surface."""
    for i in range(n):
        r = W * (0.05 + 0.075 * i + 0.02 * k)
        a = 0.30 * (1.0 - i / n) * (0.6 + 0.4 * math.sin(k * 7.0 + i))
        canvas.drawOval(skia.Rect.MakeLTRB(cx - r, wy - r * 0.16, cx + r, wy + r * 0.16),
                        _paint((0.90, 0.98, 1.0), a, width=W * 0.0045))


def _scene_objects(name, variant, W, H, k):
    """(rgb, alpha) for the object layer at this size."""
    surface = skia.Surface(W, H)
    canvas = surface.getCanvas()
    canvas.clear(skia.ColorTRANSPARENT)
    extra = []

    if name == "dip":
        path = figure_path(W, H, "reach", 0.42, 0.30 + 0.13 * k, 0.80, 2.5)
    elif name == "timeline":
        path = figure_path(W, H, "reach", 0.60, 0.15, 0.70, -1.5)
        _rail(canvas, W, H, 0.80, k)
    elif name == "hands":
        path = _hands(W, H, k, 0.5, 0.44)
        _rings(canvas, W, H, W * 0.5 - W * 0.12, 0.44 * H, k)
        _rings(canvas, W, H, W * 0.5 + W * 0.12, 0.44 * H, k)
    elif name == "waterline":
        # hands and head above the surface, the rest of the body under it
        path = figure_path(W, H, "reach", 0.5, 0.235, 0.80, 0.0)
        extra.append(("throat", 0.5, 0.245, 0.075, (1.0, 0.78, 0.66), 0.45 * (1.0 - 0.75 * min(1.0, k))))
    elif name == "sink":
        # low angle: the body fills the bottom of the frame and the surface is
        # far above it, so the shot is mostly water and light
        path = figure_path(W, H, "reach", 0.5, 0.62 + 0.10 * k, 1.25, 1.5)
    elif name == "surface":
        # no figure at all: the surface, the ripples and the light
        path = (skia.Path(), [])
        _rings(canvas, W, H, W * 0.42, 0.30 * H, k, 5)
        _rings(canvas, W, H, W * 0.66, 0.42 * H, k + 0.4, 4)
    elif name == "dark":
        # far off and pushed to the edge: only the rim light defines it
        path = figure_path(W, H, "reach", 0.33, 0.50 + 0.04 * k, 0.22, 0.0)
    else:  # cta
        path = figure_path(W, H, "spread", 0.62, 0.30, 0.36, -4.0)
        canvas.drawCircle(W * 0.5, H * 0.10, W * 0.42,
                          _paint(None, shader=rad(W * 0.5, H * 0.10, W * 0.42,
                                                  [c((1.0, 0.95, 0.82), 0.42), c((1.0, 0.95, 0.82), 0.0)])))

    path, strokes = path
    mask = path_mask(path, W, H, strokes)
    rgb, alpha = shade_mask(mask, seed=7)
    for (kind, cx, cy, r, col, st) in extra:
        rgb = glow_inside(mask, rgb, cx, cy, r, col, st)


    layer = composite(np.zeros((H, W, 3), np.float32), rgb, alpha)
    return layer, alpha


_CACHE = {}


def frame(cfg, sc, tl, dur, W, H, with_card=True):
    """One painted scene frame at local time tl (seconds)."""
    k = min(1.0, max(0.0, tl / max(dur, 0.001)))
    diagram = str(sc.get("diagram") or "waterline")
    name = diagram.partition(":")[0]
    variant = diagram.partition(":")[2]
    name = {"cutaway": "cutaway" if variant != "1" else "cutaway1"}.get(name, name)

    # the picture is all soft light, so it is painted at a fraction of the
    # frame and upscaled; the type is drawn afterwards at full size
    import os as _os
    div = float(_os.environ.get("SCENE_DIV") or (2.0 if W <= 1400 else 2.6))
    hw, hh = int(W / div), int(H / div)
    key = (sc.get("id"), name, hw, hh)
    if _CACHE and key not in _CACHE:
        _CACHE.clear()                      # one scene's water at a time
    if key not in _CACHE:
        surf = {"dip": 0.26, "timeline": 0.11, "waterline": 0.234, "hands": 0.44,
                "sink": 0.20, "surface": 0.34, "dark": 0.05, "cta": 0.30}.get(name, 0.24)
        _CACHE[key] = water_bg(hw, hh, surf=surf, seed=abs(hash(name)) % 61 + 3,
                               light=1.0 if surf > 0.2 else 0.75)
    bg = _CACHE[key]

    obj, alpha = _scene_objects(name, variant, hw, hh, k)
    comp = composite(bg, obj, alpha)
    if name in ("sink", "dark"):
        # the light goes as the body falls: the whole frame dims with the beat
        comp = comp * (1.0 - (0.35 if name == "sink" else 0.30) * k)

    bright = P.clip01(comp - 0.72) * 2.5
    comp = P.clip01(comp + P.blur(bright, hw * 0.02) * 0.45)
    rng = np.random.default_rng(int(tl * 30) % 4 + 1)
    comp = P.clip01(comp + (rng.random((hh, hw, 1)).astype(np.float32) - 0.5) * 0.014)

    img = Image.fromarray((comp * 255).astype(np.uint8)).resize((W, H), Image.LANCZOS).convert("RGBA")

    cards = sc.get("cards") or []
    if cards and with_card:
        span = dur / len(cards)
        idx = min(len(cards) - 1, int(tl / span))
        local = (tl - idx * span) / span
        ck = min(1.0, local / 0.12) if local < 0.12 else 1.0
        card(img, cfg["fonts_dir"], cards[idx]["text"],
             highlight=cards[idx].get("highlight"), k=ck)
    return img
