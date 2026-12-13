"""Vector scenes drawn from primitives.

No stock photos here: every frame is drawn with rounded polygons, two-tone
shading, dashed guides, dotted arcs, thin dimension lines and soft glows, in one
fixed warm palette. That is what makes a shot look designed instead of found.

A scene picks a diagram by name (`diagram`) and gives it the words that go on
the cream cards. The camera is applied by the caller, so nothing here needs to
know about time beyond the 0..1 progress it is handed.
"""
import math

from PIL import Image, ImageDraw, ImageFilter, ImageFont

# ------------------------------------------------------------------ palette
BG_TOP = (224, 208, 176)        # #E0D0B0
BG_BOT = (224, 216, 200)        # #E0D8C8
BROWN = (139, 106, 75)          # #8B6A4B
BROWN_D = (107, 74, 50)         # #6B4A32
BROWN_DD = (68, 48, 33)         # #443021
CARD = (248, 232, 200)          # #F8E8C8
YELLOW = (251, 202, 67)         # #FBCA43
RED = (153, 70, 53)             # #994635
INK = (46, 28, 9)               # #2E1C09
WHITE = (255, 250, 240)

FONT_CANDIDATES = ("Tajawal-Black.ttf", "Tajawal-Bold.ttf",
                   "NotoSansArabic-Bold.ttf", "NotoSansArabic-Regular.ttf")


def font(fonts_dir, size, bold=True):
    names = FONT_CANDIDATES if bold else FONT_CANDIDATES[1:]
    for name in names:
        try:
            return ImageFont.truetype(f"{fonts_dir}/{name}", size)
        except Exception:
            continue
    return ImageFont.load_default()


# ------------------------------------------------------------------ helpers
def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def rr(d, box, r, fill=None, outline=None, width=1):
    d.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=width)


def poly(d, pts, fill, outline=None, width=1):
    d.polygon(pts, fill=fill)
    if outline:
        d.line(list(pts) + [pts[0]], fill=outline, width=width, joint="curve")


def dashed_ellipse(d, cx, cy, rx, ry, color, width=2, dash=14, gap=10, start=0.0, span=6.283):
    """Dashed guide circle: the reference's quiet geometric scaffold."""
    steps = 220
    a0 = start
    while a0 < start + span:
        a1 = min(a0 + dash / max(rx, 1), start + span)
        pts = []
        n = 6
        for i in range(n + 1):
            a = a0 + (a1 - a0) * i / n
            pts.append((cx + math.cos(a) * rx, cy + math.sin(a) * ry))
        d.line(pts, fill=color, width=width)
        a0 = a1 + gap / max(rx, 1)


def dotted_arc(d, cx, cy, rx, ry, color, width=3, dots=26, start=0.0, span=3.14, r=3):
    for i in range(dots):
        a = start + span * i / max(1, dots - 1)
        x, y = cx + math.cos(a) * rx, cy + math.sin(a) * ry
        d.ellipse([x - r, y - r, x + r, y + r], fill=color)


def glow(size, cx, cy, radius, color, strength=90):
    """Soft radial light: no hard edge anywhere."""
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    steps = 26
    for i in range(steps, 0, -1):
        f = i / steps
        rad = radius * f
        a = int(strength * (1 - f) ** 1.7)
        if a <= 0:
            continue
        d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad],
                  fill=tuple(color) + (a,))
    return layer.filter(ImageFilter.GaussianBlur(radius * 0.11))


def stick_figure(d, x, y, h, color, width=None, arms="down", swim=False):
    """A stick figure exists to give scale, so it stays a stick figure."""
    w = width or max(3, int(h * 0.055))
    head = h * 0.14
    d.ellipse([x - head, y - h * 0.5 - head, x + head, y - h * 0.5 + head],
              outline=color, width=w)
    d.line([x, y - h * 0.36, x, y + h * 0.12], fill=color, width=w)
    if swim:
        d.line([x, y - h * 0.28, x - h * 0.22, y - h * 0.34], fill=color, width=w)
        d.line([x, y - h * 0.28, x + h * 0.22, y - h * 0.34], fill=color, width=w)
        d.line([x, y + h * 0.12, x - h * 0.16, y + h * 0.34], fill=color, width=w)
        d.line([x, y + h * 0.12, x + h * 0.16, y + h * 0.34], fill=color, width=w)
    else:
        d.line([x, y - h * 0.26, x - h * 0.18, y - h * 0.02], fill=color, width=w)
        d.line([x, y - h * 0.26, x + h * 0.18, y - h * 0.02], fill=color, width=w)
        d.line([x, y + h * 0.12, x - h * 0.14, y + h * 0.4], fill=color, width=w)
        d.line([x, y + h * 0.12, x + h * 0.14, y + h * 0.4], fill=color, width=w)


def label_chip(base, fonts_dir, text, cx, cy, size=None, pad=None):
    """White rounded chip with a dark-brown border, sitting on what it names."""
    size = size or int(base.width * 0.045)
    f = font(fonts_dir, size)
    tmp = ImageDraw.Draw(base)
    box = tmp.textbbox((0, 0), text, font=f)
    tw, th_ = box[2] - box[0], box[3] - box[1]
    pad = pad or int(size * 0.45)
    w, h = tw + pad * 2, th_ + pad * 1.6
    chip = Image.new("RGBA", (int(w + 6), int(h + 6)), (0, 0, 0, 0))
    cd = ImageDraw.Draw(chip)
    rr(cd, [3, 3, 3 + w, 3 + h], int(size * 0.5), fill=WHITE + (242,),
       outline=BROWN_DD + (255,), width=max(2, int(size * 0.06)))
    cd.text((3 + pad - box[0], 3 + (h - th_) / 2 - box[1]), text, font=f, fill=INK)
    base.alpha_composite(chip, (int(cx - w / 2), int(cy - h / 2)))


def dimension(base, fonts_dir, x0, x1, y, text, color=YELLOW):
    """Thin yellow dimension line with a label: measurement, not decoration."""
    d = ImageDraw.Draw(base)
    w = max(2, int(base.width * 0.004))
    d.line([x0, y, x1, y], fill=tuple(color) + (235,), width=w)
    for x in (x0, x1):
        d.line([x, y - w * 4, x, y + w * 4], fill=tuple(color) + (235,), width=w)
    if text:
        label_chip(base, fonts_dir, text, (x0 + x1) / 2, y - base.height * 0.035,
                   size=int(base.width * 0.038))


def compass(base, cx, cy, r, angle):
    d = ImageDraw.Draw(base)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=BROWN_DD + (200,),
              width=max(2, int(r * 0.09)))
    tipx, tipy = cx + math.cos(angle) * r * 0.8, cy + math.sin(angle) * r * 0.8
    d.line([cx - math.cos(angle) * r * 0.6, cy - math.sin(angle) * r * 0.6, tipx, tipy],
           fill=RED + (235,), width=max(2, int(r * 0.12)))
    d.ellipse([tipx - r * 0.12, tipy - r * 0.12, tipx + r * 0.12, tipy + r * 0.12],
              fill=RED + (255,))


def cross(base, cx, cy, size, color=RED):
    d = ImageDraw.Draw(base)
    w = max(4, int(size * 0.16))
    d.line([cx - size, cy - size, cx + size, cy + size], fill=tuple(color) + (255,), width=w)
    d.line([cx - size, cy + size, cx + size, cy - size], fill=tuple(color) + (255,), width=w)


def heart(base, cx, cy, size, color=RED):
    """Filled heart from the classic parametric curve, so there is no notch
    where two circles and a triangle would otherwise meet."""
    d = ImageDraw.Draw(base)
    s_ = size / 34.0
    pts = []
    for i in range(121):
        t = 2 * math.pi * i / 120.0
        x = 16 * math.sin(t) ** 3
        y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t)
              - math.cos(4 * t))
        pts.append((cx + x * s_, cy + y * s_))
    # a darker copy a hair down and right: volume without a paint look
    shade = tuple(max(0, int(c * 0.72)) for c in color[:3])
    off = size * 0.045
    d.polygon([(x + off, y + off) for x, y in pts], fill=shade + (255,))
    d.polygon(pts, fill=tuple(color) + (255,))


def person(base, cx, top, h, color, arms="out", legs="stand", width=None):
    """A readable person: head, neck, torso, two-segment arms and legs.

    A stick figure with straight arms reads as a symbol (an anchor, an arrow).
    This one has shoulders, elbows, hips and knees, so it reads as a body.
    """
    d = ImageDraw.Draw(base)
    w = width or max(4, int(h * 0.055))
    r = h * 0.115
    hx, hy = cx, top + r
    d.ellipse([hx - r, hy - r, hx + r, hy + r], fill=color)
    neck_y = hy + r * 0.9
    sh_y = neck_y + h * 0.05
    hip_y = top + h * 0.60
    half = h * 0.105
    d.line([(cx, neck_y - h * 0.01), (cx, sh_y)], fill=color, width=w)
    poly(d, [(cx - half, sh_y), (cx + half, sh_y),
             (cx + half * 0.82, hip_y), (cx - half * 0.82, hip_y)], color)
    for sign in (-1, 1):
        sx, sy = cx + sign * half * 0.85, sh_y + h * 0.02
        if arms == "out":
            ex, ey = sx + sign * h * 0.13, sy + h * 0.03
            ax, ay = sx + sign * h * 0.23, sy - h * 0.02
        elif arms == "up":
            ex, ey = sx + sign * h * 0.09, sy - h * 0.10
            ax, ay = sx + sign * h * 0.13, sy - h * 0.21
        else:
            ex, ey = sx + sign * h * 0.05, sy + h * 0.12
            ax, ay = sx + sign * h * 0.07, sy + h * 0.24
        d.line([(sx, sy), (ex, ey), (ax, ay)], fill=color, width=w, joint="curve")
        d.ellipse([ax - w * 0.55, ay - w * 0.55, ax + w * 0.55, ay + w * 0.55],
                  fill=color)
    for sign in (-1, 1):
        hx0 = cx + sign * half * 0.42
        if legs == "float":
            kx, ky = hx0 + sign * h * 0.10, hip_y + h * 0.12
            fx, fy = hx0 + sign * h * 0.05, hip_y + h * 0.25
        else:
            kx, ky = hx0 + sign * h * 0.02, hip_y + h * 0.15
            fx, fy = hx0 + sign * h * 0.04, hip_y + h * 0.33
        d.line([(hx0, hip_y), (kx, ky), (fx, fy)], fill=color, width=w,
               joint="curve")


# ------------------------------------------------------------------ backdrop
def backdrop(W, H):
    img = Image.new("RGB", (W, H), BG_TOP)
    d = ImageDraw.Draw(img)
    for y in range(H):
        f = y / max(1, H - 1)
        d.line([0, y, W, y], fill=(
            int(BG_TOP[0] + (BG_BOT[0] - BG_TOP[0]) * f),
            int(BG_TOP[1] + (BG_BOT[1] - BG_TOP[1]) * f),
            int(BG_TOP[2] + (BG_BOT[2] - BG_TOP[2]) * f)))
    return img.convert("RGBA")


def vignette(img, strength=64):
    W, H = img.size
    mask = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(mask)
    steps = 40
    for i in range(steps):
        f = i / steps
        inset = int(min(W, H) * 0.5 * f)
        a = int(strength * (1 - f) ** 2.2)
        d.rectangle([inset * 0.4, inset, W - inset * 0.4, H - inset], outline=a,
                    width=max(1, int(min(W, H) * 0.02)))
    dark = Image.new("RGBA", (W, H), (60, 40, 24, 255))
    dark.putalpha(mask.filter(ImageFilter.GaussianBlur(min(W, H) * 0.05)))
    img.alpha_composite(dark)
    return img


# ------------------------------------------------------------------ diagrams
def d_waterline(base, W, H, k, fonts_dir, variant=0):
    """A body at the surface: the surface line, the water, the light above."""
    d = ImageDraw.Draw(base)
    water_y = H * 0.52 + math.sin(k * 3.1) * H * 0.006
    base.alpha_composite(glow((W, H), W * 0.5, H * 0.2, W * 0.5, YELLOW, 84))
    if variant == 0:
        # head and shoulders in the air: the body is drawn first, water over it
        ph = H * 0.60
        person(base, W * 0.5, water_y - ph * 0.42, ph, INK + (255,),
               arms="out", legs="float")
    poly(d, [(0, water_y), (W, water_y - H * 0.012), (W, H), (0, H)],
         BROWN + (232,))
    poly(d, [(0, water_y), (W, water_y - H * 0.012), (W, water_y + H * 0.045),
             (0, water_y + H * 0.055)], BROWN_D + (255,))
    if variant == 1:
        # deeper view: light shafts and the whole body under the surface
        shafts = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sd = ImageDraw.Draw(shafts)
        for i in range(5):
            x = W * (0.16 + i * 0.17)
            sd.polygon([(x, water_y), (x + W * 0.05, water_y),
                        (x + W * 0.11, H * 0.95), (x + W * 0.02, H * 0.95)],
                       fill=(255, 246, 214, 46))
        base.alpha_composite(shafts)
        ph = H * 0.42
        person(base, W * 0.52, water_y + H * 0.08, ph, INK + (255,),
               arms="out", legs="float")
        bubbles = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        bd = ImageDraw.Draw(bubbles)
        for i in range(4):
            bx = W * 0.52 + math.sin(k * 6.28 + i) * W * 0.03
            by = water_y + H * (0.06 + i * 0.045)
            bd.ellipse([bx - W * 0.012, by - W * 0.012, bx + W * 0.012,
                        by + W * 0.012], fill=WHITE + (150,))
        base.alpha_composite(bubbles)
    for i in range(3):
        yy = water_y + H * (0.02 + i * 0.035)
        dotted_arc(d, W * 0.5, yy, W * (0.36 - i * 0.06), H * 0.018,
                   WHITE + (80,), width=2, dots=18, start=0.15, span=2.8, r=2)
    label_chip(base, fonts_dir, "السطح", W * 0.20, water_y - H * 0.26)
    if variant == 0:
        label_chip(base, fonts_dir, "تحت الميه", W * 0.74, water_y + H * 0.28)
    # variant 1: the submerged body and the light already say "under water";
    # a second chip would land under the phrase card.


def d_cutaway(base, W, H, k, fonts_dir, variant=0):
    """The lungs, drawn two ways: an isometric chest box or a frontal chest."""
    d = ImageDraw.Draw(base)
    if variant == 1:
        # head and chest cutaway, frontal: one wide airway from the mouth down
        # into the chest, and the flap that closes over it when you swallow.
        # Big shapes only, because this has to read at phone size.
        cx = W * 0.5
        # shoulders, so the chest reads as a body and not a box
        for sign in (-1, 1):
            d.ellipse([cx + sign * W * 0.30 - W * 0.14, H * 0.665,
                       cx + sign * W * 0.30 + W * 0.14, H * 0.815],
                      fill=BROWN_D + (255,))
        rr(d, [W * 0.04, H * 0.70, W * 0.96, H * 1.06], int(H * 0.13),
           fill=BROWN_D + (255,))
        hr = W * 0.175
        hy = H * 0.285
        d.ellipse([cx - hr, hy - hr, cx + hr, hy + hr],
                  fill=CARD + (255,), outline=BROWN_DD + (255,), width=8)
        # the neck is the same plate as the head, so head and neck read as one
        # body; the airway runs down the middle of it from the mouth
        rr(d, [cx - W * 0.115, hy + hr * 0.62, cx + W * 0.115, H * 0.77],
           int(W * 0.035), fill=CARD + (255,), outline=BROWN_DD + (255,), width=8)
        tw = W * 0.058
        tx0, tx1 = cx - tw, cx + tw
        ty0, ty1 = hy + hr * 0.72, H * 0.73
        d.rectangle([tx0, ty0, tx1, ty1], fill=(226, 206, 176, 255))
        d.line([tx0, ty0, tx0, ty1], fill=BROWN_DD + (255,), width=7)
        d.line([tx1, ty0, tx1, ty1], fill=BROWN_DD + (255,), width=7)
        # the mouth: the opening the air comes in through
        d.line([tx0, ty0, tx1, ty0], fill=BROWN_DD + (255,), width=9)
        for i in range(1, 4):
            yy = ty1 - (ty1 - ty0) * i / 4
            d.line([tx0, yy, tx1, yy], fill=BROWN_DD + (95,), width=4)
        # the swallow reflex: the flap swings down and shuts the airway
        pivot = (tx0 - W * 0.004, ty0 + H * 0.004)
        ang = math.radians(-92 + 92 * ease(k))
        ln = tw * 2.05
        tip = (pivot[0] + math.cos(ang) * ln, pivot[1] + math.sin(ang) * ln)
        d.line([pivot, tip], fill=RED + (255,), width=int(W * 0.021))
        d.ellipse([pivot[0] - W * 0.017, pivot[1] - W * 0.017,
                   pivot[0] + W * 0.017, pivot[1] + W * 0.017],
                  fill=RED + (255,), outline=INK + (255,), width=3)
        ax = cx + W * 0.20
        a0, a1 = H * 0.40, H * 0.53
        d.line([ax, a0, ax, a1], fill=YELLOW + (255,), width=8)
        poly(d, [(ax, a1 + H * 0.022), (ax - W * 0.022, a1 - H * 0.004),
                 (ax + W * 0.022, a1 - H * 0.004)], YELLOW + (255,))
        label_chip(base, fonts_dir, "الهوا", W * 0.20, H * 0.26)
        d.line([W * 0.20 + W * 0.055, H * 0.26, tx0, ty0 + H * 0.03],
               fill=BROWN_DD + (130,), width=3)
        label_chip(base, fonts_dir, "البلع", W * 0.80, H * 0.60)
        d.line([W * 0.80 - W * 0.060, H * 0.60, ax, a1 - H * 0.005],
               fill=BROWN_DD + (130,), width=3)
        return
    if variant == 2:
        cx, cy = W * 0.5, H * 0.46
        cw, ch = W * 0.30, H * 0.26
        dashed_ellipse(d, cx, cy, cw * 1.55, ch * 1.3, BROWN_D + (90,), width=3)
        rr(d, [cx - cw, cy - ch, cx + cw, cy + ch], int(cw * 0.34),
           fill=CARD + (255,), outline=BROWN_DD + (255,), width=4)
        breath = 1 + 0.05 * math.sin(k * 6.28)
        for sign in (-1, 1):
            lx = cx + sign * cw * 0.44
            rw, rh = cw * 0.30 * breath, ch * 0.50 * breath
            rr(d, [lx - rw, cy - rh, lx + rw, cy + rh], int(rw * 0.9),
               fill=(214, 150, 128, 255), outline=BROWN_DD + (255,), width=3)
        d.line([cx, cy - ch * 0.95, cx, cy - ch * 0.22], fill=BROWN_DD + (255,),
               width=7)
        for sign in (-1, 1):
            ay = cy - ch * (0.55 + 0.12 * math.sin(k * 6.28))
            x0 = cx + sign * cw * 0.98
            x1 = cx + sign * cw * 1.42
            d.line([x0, ay, x1, ay], fill=YELLOW + (255,), width=5)
            poly(d, [(x1 + sign * W * 0.014, ay),
                     (x1 - sign * W * 0.004, ay - H * 0.012),
                     (x1 - sign * W * 0.004, ay + H * 0.012)], YELLOW + (255,))
        label_chip(base, fonts_dir, "الرئة", cx - cw * 0.62, cy - ch * 1.5)
        dimension(base, fonts_dir, cx - cw, cx + cw, cy + ch * 1.3, "قفص صدري")
        return
    d = ImageDraw.Draw(base)
    cx, cy = W * 0.5, H * 0.44
    bw, bh, dep = W * 0.30, H * 0.16, W * 0.09
    top = [(cx - bw, cy - bh), (cx - bw + dep, cy - bh - dep * 0.55),
           (cx + bw + dep, cy - bh - dep * 0.55), (cx + bw, cy - bh)]
    side = [(cx + bw, cy - bh), (cx + bw + dep, cy - bh - dep * 0.55),
            (cx + bw + dep, cy + bh - dep * 0.55), (cx + bw, cy + bh)]
    front = [(cx - bw, cy - bh), (cx + bw, cy - bh), (cx + bw, cy + bh), (cx - bw, cy + bh)]
    dashed_ellipse(d, cx, cy + H * 0.02, bw * 1.5, bh * 2.2, BROWN_D + (90,), width=3)
    poly(d, side, BROWN_D + (255,))
    poly(d, top, (170, 136, 102, 255))
    poly(d, front, CARD + (255,), outline=BROWN_DD + (255,), width=4)
    # two lungs, breathing
    breath = 1 + 0.05 * math.sin(k * 6.28)
    for sign in (-1, 1):
        lx = cx + sign * bw * 0.34
        ly = cy + bh * 0.1
        rw, rh = bw * 0.26 * breath, bh * 0.52 * breath
        rr(d, [lx - rw, ly - rh, lx + rw, ly + rh * 0.9], int(rw * 0.8),
           fill=(214, 150, 128, 255), outline=BROWN_DD + (255,), width=3)
        d.line([lx, ly - rh, lx, ly - rh * 1.5], fill=BROWN_DD + (255,), width=6)
    d.line([cx, cy - bh * 0.6, cx, cy - bh * 1.4], fill=BROWN_DD + (255,), width=6)
    stick_figure(d, cx + bw * 1.9, cy + bh * 1.5, H * 0.22, BROWN_DD + (255,))
    label_chip(base, fonts_dir, "الرئة", cx - bw * 0.9, cy - bh * 1.9)
    dimension(base, fonts_dir, cx - bw, cx + bw, cy + bh * 1.9, "قفص صدري")


def d_dip(base, W, H, k, fonts_dir, variant=0):
    """The moment itself: the surface climbs up a standing body."""
    d = ImageDraw.Draw(base)
    e = ease(k)
    base.alpha_composite(glow((W, H), W * 0.5, H * 0.12, W * 0.52, YELLOW, 76))
    water_y = H * (0.74 - 0.44 * e)
    # water first, body over it: the line crossing the body has to be visible,
    # and the body has to stay readable once it is under the surface
    poly(d, [(0, water_y), (W, water_y - H * 0.010), (W, H), (0, H)],
         BROWN + (232,))
    poly(d, [(0, water_y), (W, water_y - H * 0.010), (W, water_y + H * 0.050),
             (0, water_y + H * 0.060)], BROWN_D + (255,))
    person(base, W * 0.46, H * 0.18, H * 0.52, BROWN_DD + (255,),
           arms="out", legs="stand")
    for i in range(3):
        yy = water_y + H * (0.045 + i * 0.042)
        dotted_arc(d, W * 0.5, yy, W * (0.32 - i * 0.05), H * 0.016,
                   WHITE + (95,), width=2, dots=16, start=0.2, span=2.7, r=2)
    for i in range(3):
        bx = W * 0.46 + math.sin(k * 5.0 + i * 1.7) * W * 0.045
        by = water_y + H * (0.06 + i * 0.035)
        d.ellipse([bx - W * 0.011, by - W * 0.011, bx + W * 0.011,
                   by + W * 0.011], fill=WHITE + (120,))
    ax = W * 0.82
    a0, a1 = water_y + H * 0.085, water_y - H * 0.055
    d.line([ax, a0, ax, a1], fill=YELLOW + (255,), width=8)
    poly(d, [(ax, a1 - H * 0.022), (ax - W * 0.021, a1 + H * 0.004),
             (ax + W * 0.021, a1 + H * 0.004)], YELLOW + (255,))
    label_chip(base, fonts_dir, "المية بتعلى", W * 0.60, H * 0.085)


def d_brain(base, W, H, k, fonts_dir, variant=0):
    """What the body protects first: the brain, ahead of the other organs."""
    d = ImageDraw.Draw(base)
    e = ease(k)
    base.alpha_composite(glow((W, H), W * 0.5, H * 0.34, W * 0.46, YELLOW, 70))
    cx, cy = W * 0.5, H * 0.36
    hr = W * 0.235
    d.ellipse([cx - hr, cy - hr, cx + hr, cy + hr],
              fill=CARD + (255,), outline=BROWN_DD + (255,), width=8)
    # the brain: overlapping lobes, drawn inside the head
    lobes = [(-0.36, -0.10, 0.40), (0.02, -0.26, 0.36), (0.34, -0.02, 0.34),
             (-0.10, 0.10, 0.38), (0.20, 0.22, 0.30), (-0.34, 0.26, 0.28)]
    for dx, dy, rr_ in lobes:
        bx, by = cx + dx * hr, cy + dy * hr
        rx = rr_ * hr
        d.ellipse([bx - rx, by - rx * 0.86, bx + rx, by + rx * 0.86],
                  fill=(214, 150, 128, 255), outline=BROWN_DD + (170,), width=3)
    d.line([cx, cy + hr * 0.62, cx, cy + hr * 0.92], fill=BROWN_DD + (255,), width=9)
    # the other organs, waiting their turn
    for i, ox in enumerate((0.28, 0.5, 0.72)):
        bx = W * ox
        by = H * 0.70
        rr(d, [bx - W * 0.062, by - H * 0.028, bx + W * 0.062, by + H * 0.028],
           int(W * 0.022), fill=BROWN + (255,), outline=BROWN_DD + (150,), width=3)
    # the flow goes to the brain first
    ax = cx
    a0, a1 = H * 0.665, H * 0.60
    d.line([ax, a0, ax, a1], fill=RED + (255,), width=int(W * 0.016))
    poly(d, [(ax, a1 - H * 0.022), (ax - W * 0.020, a1 + H * 0.004),
             (ax + W * 0.020, a1 + H * 0.004)], RED + (255,))
    label_chip(base, fonts_dir, "المخ", W * 0.76, H * 0.24)
    d.line([W * 0.76 - W * 0.050, H * 0.24, cx + hr * 0.55, cy - hr * 0.45],
           fill=BROWN_DD + (130,), width=3)


def d_depth(base, W, H, k, fonts_dir, variant=0):
    """A depth gauge: how far down the body is, drawn as a scale."""
    d = ImageDraw.Draw(base)
    x = W * 0.5
    top, bot = H * 0.2, H * 0.72
    d.line([x, top, x, bot], fill=BROWN_DD + (255,), width=6)
    for i in range(9):
        y = top + (bot - top) * i / 8
        d.line([x - W * 0.03, y, x + W * 0.03, y], fill=BROWN_DD + (200,), width=3)
    pos = top + (bot - top) * ease(k) * 0.85
    base.alpha_composite(glow((W, H), x, pos, W * 0.16, YELLOW, 110))
    d.ellipse([x - W * 0.045, pos - W * 0.045, x + W * 0.045, pos + W * 0.045],
              fill=RED + (255,), outline=INK + (255,), width=3)
    person(base, x + W * 0.24, pos - H * 0.04, H * 0.30, BROWN_DD + (255,),
           arms="out", legs="float")
    dimension(base, fonts_dir, x - W * 0.22, x, top + (bot - top) * 0.5, "3 متر")
    label_chip(base, fonts_dir, "العمق", x, top - H * 0.05)


def d_pulse(base, W, H, k, fonts_dir, variant=0):
    """A heartbeat that speeds up as the shot runs."""
    d = ImageDraw.Draw(base)
    y0 = H * 0.42
    heart(base, W * 0.24, y0 - H * 0.06, W * 0.13)
    pts = []
    beats = 4
    for i in range(240):
        t = i / 239
        x = W * 0.36 + t * W * 0.56
        phase = (t * beats + k * 0.6) % 1.0
        spike = 0.0
        if 0.42 < phase < 0.58:
            spike = math.sin((phase - 0.42) / 0.16 * math.pi)
        pts.append((x, y0 - spike * H * 0.13))
    # the trace is drawn on, left to right, instead of appearing complete
    f_on = ease(min(1.0, k * 1.5))
    n = max(2, int(len(pts) * f_on))
    d.line(pts[:n], fill=RED + (255,), width=max(4, int(W * 0.009)), joint="curve")
    dashed_ellipse(d, W * 0.24, y0 - H * 0.06, W * 0.1, W * 0.1, BROWN_D + (90,), width=2)
    if k > 0.35:
        label_chip(base, fonts_dir, "النبض", W * 0.24, y0 + H * 0.06)


def d_wrong(base, W, H, k, fonts_dir, variant=0):
    """Two options, one crossed out in terracotta: the mistake and the fix."""
    d = ImageDraw.Draw(base)
    left, right = W * 0.27, W * 0.73
    # nothing in this beat is static: the figures rise into place with easing,
    # the cross draws itself on, then the tick, then the two labels
    for j, (cx, crossed) in enumerate(((left, True), (right, False))):
        p_in = ease(min(1.0, max(0.0, (k - j * 0.10) * 1.9)))
        rise = (1 - p_in) * H * 0.14
        h = H * 0.34 * (0.88 + 0.12 * p_in)
        dashed_ellipse(d, cx, H * 0.42, W * 0.19, W * 0.19, BROWN_D + (110,), width=3)
        person(base, cx + W * 0.004, H * 0.268 + rise, h, (74, 46, 26, 255),
               arms="out" if crossed else "down", legs="float")
        person(base, cx, H * 0.26 + rise, h, BROWN_DD + (255,),
               arms="out" if crossed else "down", legs="float")
    pc = ease(min(1.0, max(0.0, (k - 0.18) * 2.2)))
    if pc > 0:
        r = W * 0.112 * pc
        w = max(4, int(W * 0.112 * 0.16))
        d.line([left - r, H * 0.42 - r, left + r, H * 0.42 + r],
               fill=RED + (255,), width=w)
        d.line([left - r, H * 0.42 + r, left + r, H * 0.42 - r],
               fill=RED + (255,), width=w)
    pt = ease(min(1.0, max(0.0, (k - 0.40) * 2.4)))
    if pt > 0:
        tick = [(right + W * 0.10, H * 0.30), (right + W * 0.15, H * 0.35),
                (right + W * 0.24, H * 0.22)]
        n = max(2, int(len(tick) * pt) + 1)
        d.line(tick[:n], fill=YELLOW + (255,), width=max(6, int(W * 0.014)),
               joint="curve")
    if k > 0.45:
        label_chip(base, fonts_dir, "غلط", left, H * 0.63)
    if k > 0.55:
        label_chip(base, fonts_dir, "صح", right, H * 0.63)


def d_timeline(base, W, H, k, fonts_dir, variant=0):
    """Time as the subject: the scale fills the frame, not one dot on a line."""
    d = ImageDraw.Draw(base)
    marks = ["0", "30", "60", "90"]
    t = ease(k)
    if variant == 0:
        y = H * 0.52
        x0, x1 = W * 0.09, W * 0.91
        px = x0 + (x1 - x0) * t
        for yy in (H * 0.24, H * 0.40, H * 0.66, H * 0.80):
            for x in range(int(x0), int(x1), int(W * 0.055)):
                d.line([x, yy, x + W * 0.026, yy], fill=BROWN_DD + (52,), width=3)
        d.rounded_rectangle([x0, y - H * 0.020, x1, y + H * 0.020],
                            radius=int(H * 0.02), fill=BROWN_DD + (64,))
        d.rounded_rectangle([x0, y - H * 0.020, max(px, x0 + H * 0.03),
                             y + H * 0.020],
                            radius=int(H * 0.02), fill=YELLOW + (255,))
        d.line([px, H * 0.14, px, y - H * 0.02], fill=BROWN_DD + (90,), width=3)
        f = font(fonts_dir, int(W * 0.072))
        for i, lab in enumerate(marks):
            ap = ease(min(1.0, max(0.0, (k - i * 0.09) * 2.6)))
            if ap <= 0:
                continue
            x = x0 + (x1 - x0) * i / (len(marks) - 1)
            d.line([x, y - H * 0.055 * ap, x, y + H * 0.055 * ap],
                   fill=BROWN_DD + (int(190 * ap),), width=5)
            box = d.textbbox((0, 0), lab, font=f)
            d.text((x - (box[2] - box[0]) / 2, y + H * 0.075 + (1 - ap) * H * 0.02),
                   lab, font=f, fill=INK + (int(235 * ap),))
        base.alpha_composite(glow((W, H), px, y, W * 0.16, YELLOW, 130))
        d.ellipse([px - W * 0.034, y - W * 0.034, px + W * 0.034, y + W * 0.034],
                  fill=RED + (255,), outline=INK + (255,), width=3)
        if k > 0.20:
            label_chip(base, fonts_dir, "ثانية", px, y - H * 0.12)
        return
    # stage strip: the same scale as four full-width rows, the live one lit
    rows = ["0", "30", "60", "90"]
    top, bot = H * 0.24, H * 0.72
    step = (bot - top) / (len(rows) - 1)
    active = min(int(t * (len(rows) - 1) + 0.5), len(rows) - 1)
    f = font(fonts_dir, int(W * 0.075))
    for i, lab in enumerate(rows):
        y = top + step * i
        lit = i == active
        rr(d, [W * 0.10, y - H * 0.045, W * 0.90, y + H * 0.045],
           int(H * 0.045), fill=(YELLOW + (255,)) if lit else (BROWN_DD + (40,)))
        box = d.textbbox((0, 0), lab, font=f)
        d.text((W * 0.15, y - (box[3] - box[1]) / 2 - box[1]), lab, font=f,
               fill=INK + (255,) if lit else INK + (150,))
        d.line([W * 0.26, y, W * 0.86, y],
               fill=INK + (90,) if lit else INK + (40,), width=3)
    y = top + step * active
    base.alpha_composite(glow((W, H), W * 0.5, y, W * 0.22, YELLOW, 70))
    label_chip(base, fonts_dir, "ثانية", W * 0.30, top - H * 0.09)


def d_cta(base, W, H, k, fonts_dir, variant=0):
    """The last beat: one heart, one arrow, nothing else."""
    d = ImageDraw.Draw(base)
    beat = 1 + 0.08 * math.sin(k * 6.28 * 2)
    p_h = ease(min(1.0, k * 1.5))
    over = 1 + 0.10 * math.sin(min(1.0, k * 1.5) * math.pi)
    base.alpha_composite(glow((W, H), W * 0.5, H * 0.42, W * 0.34, YELLOW,
                              int(90 * p_h)))
    heart(base, W * 0.5, H * 0.4, W * 0.26 * beat * p_h * over)
    p_a = ease(min(1.0, max(0.0, (k - 0.22) * 1.8)))
    ax0 = W * 0.34
    ax1 = ax0 + (W * 0.66 - ax0) * p_a
    ay = H * 0.58
    d.line([ax0, ay, ax1, ay], fill=BROWN_DD + (255,), width=max(5, int(W * 0.011)))
    if p_a > 0.85:
        poly(d, [(ax1 + W * 0.03, ay), (ax1 - W * 0.01, ay - H * 0.02),
                 (ax1 - W * 0.01, ay + H * 0.02)], BROWN_DD + (255,))


DIAGRAMS = {
    "dip": d_dip,
    "brain": d_brain,
    "waterline": d_waterline,
    "cutaway": d_cutaway,
    "depth": d_depth,
    "pulse": d_pulse,
    "wrong": d_wrong,
    "timeline": d_timeline,
    "cta": d_cta,
}


# ------------------------------------------------------------------ cards
def card(base, fonts_dir, phrase, highlight=None, k=1.0, width_ratio=0.88):
    """One cream card, one phrase, one yellow marker swipe under it.

    The swipe sits behind the whole phrase (a marker stroke under a line of
    writing), which is also the only way to keep Arabic letter joins intact:
    the phrase has to be drawn as one shaped run, not word by word.
    """
    W, H = base.size
    d = ImageDraw.Draw(base)
    size = int(W * 0.062)
    min_size = int(size * 0.62)
    tmp = ImageDraw.Draw(base)
    max_text_w = W * width_ratio - W * 0.1
    f = font(fonts_dir, size)
    while size > min_size:
        box = tmp.textbbox((0, 0), phrase, font=f)
        if box[2] - box[0] <= max_text_w:
            break
        size -= max(1, int(W * 0.002))
        f = font(fonts_dir, size)
    box = tmp.textbbox((0, 0), phrase, font=f)
    tw, th_ = box[2] - box[0], box[3] - box[1]
    pad_x, pad_y = int(W * 0.05), int(H * 0.022)
    # one card width for the whole video: a card that hugs its own text makes
    # the plate jump between scenes, which reads as a mistake
    cw = int(W * width_ratio)
    ch = th_ + pad_y * 2
    x0 = (W - cw) / 2
    y1 = H * 0.92
    y0 = y1 - ch
    ease_k = ease(k)
    rise = (1 - ease_k) * H * 0.04
    card_img = Image.new("RGBA", (int(cw + 8), int(ch + 8)), (0, 0, 0, 0))
    cd = ImageDraw.Draw(card_img)
    rr(cd, [4, 4, 4 + cw, 4 + ch], int(W * 0.013), fill=CARD + (252,),
       outline=(196, 176, 148, 255), width=2)
    base.alpha_composite(card_img, (int(x0), int(y0 - rise)))
    tx = x0 + (cw - tw) / 2 - box[0]
    ty = y0 + pad_y - box[1] - rise
    # the marker stroke: one skewed band behind the line, measured from where
    # the phrase actually landed so it always spans the whole line
    bb = d.textbbox((tx, ty), phrase, font=f)
    sx = bb[0] - W * 0.012
    sw = (bb[2] - bb[0]) + W * 0.024
    sy = ty + th_ * 0.92
    sh = th_ * 0.52
    skew = int(W * 0.008)
    # the swipe lands while the line is spoken: it travels from the end of the
    # phrase (right, for Arabic) back to its start instead of appearing whole
    grow = ease(min(1.0, max(0.0, k) * 1.7))
    sw = max(1.0, sw * grow)
    x0b = sx + (bb[2] - bb[0] + W * 0.024) - sw
    poly(d, [(x0b, sy + sh), (x0b + skew, sy),
             (x0b + sw + skew, sy + 3), (x0b + sw, sy + sh + 3)], YELLOW + (238,))
    d.text((tx, ty), phrase, font=f, fill=INK)


def draw_scene(W, H, diagram, progress, fonts_dir):
    """One vector frame: backdrop, diagram, vignette. Camera is applied outside."""
    base = backdrop(W, H)
    name, _, var = str(diagram or "").partition(":")
    fn = DIAGRAMS.get(name) or d_waterline
    try:
        variant = int(var or 0)
    except ValueError:
        variant = 0
    fn(base, W, H, progress, fonts_dir, variant=variant)
    return vignette(base, 58)
