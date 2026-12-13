"""The three cover directions, drawn with primitives only.

A cover has to read at 270 px, so each of these is built the same way: a bright
surface, a dark depth, one silhouette that reads as a body, and light doing the
work. No photos, no model output.

    under  - the head just under the surface, both arms reaching up
    deep   - low angle from the bottom, looking up at the bright surface
    hands  - hands breaking the surface, the body dark below

Each returns an RGB image at cfg["size"] with nothing written on it: the
headline plate is drawn by cover.py on top.
"""
import math

from PIL import Image, ImageDraw, ImageFilter

# palette: warm light above the water, teal going to navy below it
AIR_TOP = (252, 238, 208)
AIR_BOT = (243, 218, 176)
SUN = (255, 250, 226)
WATER_TOP = (58, 156, 164)
WATER_MID = (18, 86, 104)
WATER_DEEP = (6, 30, 44)
SURFACE = (247, 240, 214)
BODY = (14, 24, 28)
BODY_DEEP = (8, 16, 20)
HAIR = (26, 18, 14)
CAUSTIC = (255, 252, 232)
BUBBLE = (232, 248, 246)


def vgrad(W, H, top, bottom, y0=0.0, y1=1.0, power=1.0):
    """A vertical gradient between two colours over the band y0..y1.

    power < 1 darkens faster than it brightens, which is how deep water falls
    off; the default is a straight line.
    """
    img = Image.new("RGB", (W, H), top)
    d = ImageDraw.Draw(img)
    a, b = int(H * y0), int(H * y1)
    for y in range(a, b):
        t = (y - a) / max(1, b - a - 1)
        t = t ** power
        c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        d.line([(0, y), (W, y)], fill=c)
    return img


def surface_wave(W, y, amp, freq=2.2, phase=0.0, steps=120):
    """The water line as a polyline, so it is never a dead straight edge."""
    pts = []
    for i in range(steps + 1):
        x = W * i / steps
        yy = y + math.sin(x / W * math.pi * 2 * freq + phase) * amp
        pts.append((x, yy))
    return pts


def draw_surface(d, W, y, amp, glow_h=0.02, H=None):
    """The bright plane: a wave, a lit band under it, a soft bloom above."""
    H = H or W * 2
    band = int(H * glow_h)
    d.polygon([(0, H), (W, H)] + [(W, y + amp), (0, y + amp)],
              fill=None) if False else None
    d.line(surface_wave(W, y, amp), fill=SURFACE, width=max(4, int(W * 0.006)),
           joint="curve")
    # light spilling down from the surface
    d.line(surface_wave(W, y + band * 0.35, amp * 0.9, phase=0.6),
           fill=(255, 250, 230), width=max(3, int(W * 0.003)), joint="curve")


def rays(img, W, H, cx, y_top, y_bot, n=5, spread=0.9, alpha=30):
    """Light shafts from the surface down into the water, blurred."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for i in range(n):
        t = (i + 0.5) / n - 0.5
        x0 = cx + t * W * 0.55
        w0 = W * (0.030 + 0.014 * math.sin(i * 1.7))
        x1 = cx + t * W * spread
        w1 = w0 * 2.4
        d.polygon([(x0 - w0, y_top), (x0 + w0, y_top),
                   (x1 + w1, y_bot), (x1 - w1, y_bot)],
                  fill=(255, 248, 220, alpha))
    layer = layer.filter(ImageFilter.GaussianBlur(W * 0.02))
    img.alpha_composite(layer) if img.mode == "RGBA" else img.paste(
        Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB"), (0, 0))


def caustics(d, W, H, y, n=3, alpha=110):
    """Bright broken lines just under the surface."""
    for i in range(n):
        pts = []
        yy0 = y + H * (0.012 + i * 0.016)
        for j in range(61):
            x = W * j / 60
            yy = yy0 + math.sin(x / W * math.pi * (3 + i) + i * 1.3) * H * 0.006
            pts.append((x, yy))
        d.line(pts, fill=CAUSTIC + (alpha - i * 22,), width=max(2, int(W * 0.004)),
               joint="curve")


def bubbles(d, W, H, spots, r=0.008, alpha=170):
    for bx, by, s in spots:
        rr = W * r * s
        d.ellipse([bx - rr, by - rr, bx + rr, by + rr],
                  outline=BUBBLE + (alpha,), width=max(2, int(W * 0.004)))
        d.ellipse([bx - rr * 0.35, by - rr * 0.55, bx + rr * 0.15, by - rr * 0.15],
                  fill=BUBBLE + (alpha, ))


def ripple(d, cx, cy, rx, ry, color, width=3, alpha=150):
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], outline=color + (alpha,),
              width=width)


def depth_fade(img, y0=0.60, y1=1.0, color=WATER_DEEP, strength=210):
    """Sink the bottom of the frame into the dark, so nothing ends on an edge."""
    W, H = img.size
    veil = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(veil)
    a, b = int(H * y0), int(H * y1)
    for y in range(a, b):
        t = (y - a) / max(1, b - a - 1)
        d.line([(0, y), (W, y)], fill=color + (int(strength * t ** 1.4),))
    img.alpha_composite(veil)
    return img


def blur_below(img, y, radius):
    """Refraction: everything under the surface is softened a little."""
    W, H = img.size
    if y >= H - 2:
        return img
    crop = img.crop((0, int(y), W, H)).filter(ImageFilter.GaussianBlur(radius))
    img.paste(crop, (0, int(y)))
    return img


def head(base, cx, cy, r, color=BODY, hair=True, tilt=0.0):
    """A head with a hairline, so it is a person and not a dot."""
    d = ImageDraw.Draw(base)
    d.ellipse([cx - r, cy - r * 1.06, cx + r, cy + r * 1.10], fill=color + (255,))
    if hair:
        # the hair sits on the crown and dips at the brow, one filled shape
        pts = []
        for i in range(41):
            t = i / 40
            a = math.pi * (1.02 + t * 0.96)
            pts.append((cx + math.cos(a) * r * 1.03,
                        cy + math.sin(a) * r * 1.06 * 0.98 - r * 0.06))
        pts.append((cx + r * 1.02, cy - r * 0.10))
        pts.append((cx - r * 1.02, cy - r * 0.10))
        d.polygon(pts, fill=HAIR + (255,))
    # neck and shoulders
    d.rectangle([cx - r * 0.34, cy + r * 0.86, cx + r * 0.34, cy + r * 1.5],
                fill=color + (255,))
    d.polygon([(cx - r * 1.5, cy + r * 3.1), (cx + r * 1.5, cy + r * 3.1),
               (cx + r * 0.95, cy + r * 1.35), (cx - r * 0.95, cy + r * 1.35)],
              fill=color + (255,))


def arm(d, pts, w, color=BODY):
    d.line(pts, fill=color + (255,), width=int(w), joint="curve")
    for p in (pts[0], pts[-1]):
        d.ellipse([p[0] - w / 2, p[1] - w / 2, p[0] + w / 2, p[1] + w / 2],
                  fill=color + (255,))


def hand(d, cx, cy, s, angle=0.0, color=BODY, fingers=4):
    """A mitten-shaped hand: a palm and fanned fingers, readable at 270 px."""
    def rot(px, py):
        ca, sa = math.cos(angle), math.sin(angle)
        return (cx + px * ca - py * sa, cy + px * sa + py * ca)
    palm = [rot(-s * 0.62, -s * 0.30), rot(s * 0.62, -s * 0.34),
            rot(s * 0.55, s * 0.62), rot(-s * 0.55, s * 0.60)]
    d.polygon(palm, fill=color + (255,))
    for i in range(fingers):
        fx = -s * 0.48 + i * (s * 0.33)
        base_pt = rot(fx, -s * 0.28)
        tip = rot(fx + (i - 1.5) * s * 0.05, -s * (1.12 - abs(i - 1.5) * 0.10))
        d.line([base_pt, tip], fill=color + (255,), width=int(s * 0.24))
        d.ellipse([tip[0] - s * 0.12, tip[1] - s * 0.12,
                   tip[0] + s * 0.12, tip[1] + s * 0.12], fill=color + (255,))
    thumb = rot(-s * 0.55, s * 0.15)
    thumb_tip = rot(-s * 1.05, -s * 0.10)
    d.line([thumb, thumb_tip], fill=color + (255,), width=int(s * 0.26))
    d.ellipse([thumb_tip[0] - s * 0.13, thumb_tip[1] - s * 0.13,
               thumb_tip[0] + s * 0.13, thumb_tip[1] + s * 0.13],
              fill=color + (255,))


# ---------------------------------------------------------------- directions
def art_under(W, H):
    """(a) the head just under the surface, both arms reaching up."""
    surf = H * 0.50
    img = vgrad(W, H, AIR_TOP, AIR_BOT, 0, surf / H).convert("RGBA")
    deep = vgrad(W, H, WATER_TOP, WATER_DEEP, surf / H, 1, power=0.62).convert("RGBA")
    img.paste(deep, (0, int(surf)))
    # sun above the water
    sun = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sun)
    sd.ellipse([W * 0.5 - W * 0.30, surf - W * 0.34, W * 0.5 + W * 0.30,
                surf + W * 0.02], fill=(255, 248, 220, 90))
    img.alpha_composite(sun.filter(ImageFilter.GaussianBlur(W * 0.05)))
    rays(img, W, H, W * 0.5, surf, H * 1.02, n=5, alpha=26)
    d = ImageDraw.Draw(img)
    # the body: head under the surface, shoulders below, arms up through it
    cx = W * 0.5
    r = W * 0.115
    hy = surf + r * 0.95
    head(img, cx, hy, r)
    d = ImageDraw.Draw(img)
    # shoulders and torso: a body, not a blob
    d.polygon([(cx - r * 1.55, hy + r * 5.4), (cx + r * 1.55, hy + r * 5.4),
               (cx + r * 1.05, hy + r * 1.30), (cx - r * 1.05, hy + r * 1.30)],
              fill=BODY + (255,))
    for sign in (-1, 1):
        sx = cx + sign * r * 1.05
        arm(d, [(sx, hy + r * 1.45), (sx + sign * r * 0.95, surf - H * 0.075),
                (sx + sign * r * 1.02, surf - H * 0.175)], r * 0.46)
        hand(d, sx + sign * r * 1.05, surf - H * 0.215, r * 0.55,
             angle=sign * 0.40)
    img = blur_below(img, surf + H * 0.004, W * 0.004)
    d = ImageDraw.Draw(img)
    # the surface goes back on top of the blurred water so it stays crisp
    draw_surface(d, W, surf, H * 0.008, glow_h=0.02, H=H)
    caustics(d, W, H, surf, n=3)
    for sign in (-1, 1):
        ripple(d, cx + sign * r * 1.28, surf + H * 0.004, r * 1.15, H * 0.012,
               CAUSTIC, width=max(3, int(W * 0.004)))
    img = depth_fade(img, 0.66, 1.0, WATER_DEEP, 205)
    d = ImageDraw.Draw(img)
    bubbles(d, W, H, [(cx - r * 0.9, surf + H * 0.10, 1.0),
                      (cx + r * 0.4, surf + H * 0.16, 0.7),
                      (cx + r * 1.3, surf + H * 0.24, 0.5),
                      (cx - r * 0.2, surf + H * 0.33, 0.45)])
    return img.convert("RGB")


def art_deep(W, H):
    """(b) low angle from the bottom, looking up at the bright surface."""
    img = vgrad(W, H, (198, 238, 232), WATER_DEEP, 0, 1, power=0.70).convert("RGBA")
    # the surface seen from below: a bright disc with a bloom
    disc = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dd = ImageDraw.Draw(disc)
    cx, cy = W * 0.5, H * 0.345
    dd.ellipse([cx - W * 0.54, cy - H * 0.140, cx + W * 0.54, cy + H * 0.140],
               fill=(255, 250, 228, 235))
    dd.ellipse([cx - W * 0.36, cy - H * 0.086, cx + W * 0.36, cy + H * 0.086],
               fill=(255, 253, 240, 255))
    img.alpha_composite(disc)
    img.alpha_composite(disc.filter(ImageFilter.GaussianBlur(W * 0.06)))
    rays(img, W, H, cx, cy + H * 0.06, H * 1.05, n=6, spread=1.15, alpha=34)
    d = ImageDraw.Draw(img)
    # the body, small and dark against the light, far above
    b = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(b)
    hr = W * 0.072
    hx, hy = cx + W * 0.01, cy + H * 0.045
    # head with hair, then shoulders, torso and limbs thick enough to be a body
    bd.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=BODY_DEEP + (248,))
    bd.ellipse([hx - hr * 1.02, hy - hr * 1.12, hx + hr * 1.02, hy + hr * 0.2],
               fill=(6, 10, 14, 248))
    bd.polygon([(hx - hr * 1.9, hy + hr * 3.6), (hx + hr * 1.9, hy + hr * 3.6),
                (hx + hr * 1.25, hy + hr * 1.15), (hx - hr * 1.25, hy + hr * 1.15)],
               fill=BODY_DEEP + (240,))
    for sign in (-1, 1):
        bd.line([(hx + sign * hr * 1.15, hy + hr * 1.35),
                 (hx + sign * hr * 2.5, hy + hr * 0.55),
                 (hx + sign * hr * 3.6, hy + hr * 1.9)],
                fill=BODY_DEEP + (240,), width=int(hr * 0.72), joint="curve")
        bd.line([(hx + sign * hr * 0.85, hy + hr * 3.4),
                 (hx + sign * hr * 1.5, hy + hr * 5.0),
                 (hx + sign * hr * 2.3, hy + hr * 6.4)],
                fill=BODY_DEEP + (232,), width=int(hr * 0.80), joint="curve")
    img.alpha_composite(b.filter(ImageFilter.GaussianBlur(W * 0.002)))
    d = ImageDraw.Draw(img)
    bubbles(d, W, H, [(W * 0.42, H * 0.52, 1.1), (W * 0.46, H * 0.44, 0.7),
                      (W * 0.55, H * 0.60, 0.9), (W * 0.51, H * 0.72, 0.55),
                      (W * 0.38, H * 0.80, 0.6), (W * 0.60, H * 0.86, 0.45)],
            alpha=120)
    return img.convert("RGB")


def art_hands(W, H):
    """(c) hands breaking the surface, the body dark below."""
    surf = H * 0.44
    img = vgrad(W, H, AIR_TOP, AIR_BOT, 0, surf / H).convert("RGBA")
    deep = vgrad(W, H, WATER_TOP, WATER_DEEP, surf / H, 1).convert("RGBA")
    img.paste(deep, (0, int(surf)))
    rays(img, W, H, W * 0.5, surf, H * 1.02, n=4, alpha=24)
    # the body, far below and out of focus
    body = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(body)
    r = W * 0.085
    cx = W * 0.5
    by = surf + H * 0.20
    bd.ellipse([cx - r, by - r, cx + r, by + r], fill=BODY_DEEP + (215,))
    bd.polygon([(cx - r * 1.6, by + r * 4.2), (cx + r * 1.6, by + r * 4.2),
                (cx + r * 1.0, by + r * 1.4), (cx - r * 1.0, by + r * 1.4)],
               fill=BODY_DEEP + (200,))
    for sign in (-1, 1):
        bd.line([(cx + sign * r * 1.2, by + r * 1.7),
                 (cx + sign * r * 2.2, by + r * 0.4)],
                fill=BODY_DEEP + (200,), width=int(r * 0.6), joint="curve")
    img.alpha_composite(body.filter(ImageFilter.GaussianBlur(W * 0.012)))
    d = ImageDraw.Draw(img)
    # two hands through the surface, the arms falling away into the deep
    for sign, hx in ((-1, W * 0.355), (1, W * 0.635)):
        hy = surf - H * 0.055 if sign < 0 else surf - H * 0.075
        # the arm runs from the hand down through the surface into the deep,
        # toward the body, so the hands are attached to something
        arm(d, [(hx + sign * W * 0.012, hy + H * 0.012),
                (hx + sign * W * 0.030, hy + H * 0.115),
                (cx + sign * W * 0.075, by + H * 0.010)], W * 0.050)
        hand(d, hx, hy, W * 0.105, angle=sign * 0.30)
        ripple(d, hx, surf + H * 0.006, W * 0.10, H * 0.014, CAUSTIC,
               width=max(3, int(W * 0.004)))
        ripple(d, hx, surf + H * 0.012, W * 0.15, H * 0.020, CAUSTIC,
               width=max(2, int(W * 0.003)), alpha=90)
    img = depth_fade(img, 0.68, 1.0, WATER_DEEP, 200)
    d = ImageDraw.Draw(img)
    draw_surface(d, W, surf, H * 0.007, glow_h=0.02, H=H)
    caustics(d, W, H, surf, n=3)
    bubbles(d, W, H, [(W * 0.42, H * 0.60, 0.9), (W * 0.58, H * 0.66, 0.7),
                      (W * 0.50, H * 0.74, 0.5), (W * 0.34, H * 0.82, 0.6),
                      (W * 0.66, H * 0.88, 0.45)])
    return img.convert("RGB")


ARTS = {
    "under": art_under,
    "deep": art_deep,
    "hands": art_hands,
}


def art_for(name):
    return ARTS.get((name or "under").lower(), art_under)
