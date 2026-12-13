#!/usr/bin/env python3
"""Cover from the 3D phone render: the frame, then the card and the marker."""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageDraw, ImageFilter  # noqa: E402
from pipeline import vector as V  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frame", required=True)
    ap.add_argument("--headline", required=True)
    ap.add_argument("--kicker", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--fonts", default="assets/fonts")
    a = ap.parse_args()

    img = Image.open(a.frame).convert("RGBA")
    W, H = img.size

    # a soft darkening at the top so the headline has something to sit on
    scrim = Image.new("RGBA", (W, int(H * 0.42)), (0, 0, 0, 0))
    sd = ImageDraw.Draw(scrim)
    for i in range(60):
        f = i / 59
        sd.rectangle([0, int(H * 0.42 * f), W, int(H * 0.42 * (f + 0.02))],
                     fill=(46, 28, 9, int(120 * (1 - f) ** 1.6)))
    img.alpha_composite(scrim, (0, 0))

    d = ImageDraw.Draw(img)

    # headline: the same dark ink as the cards, big, upper third
    size = int(W * 0.135)
    f = V.font(a.fonts, size)
    box = d.textbbox((0, 0), a.headline, font=f)
    tw = box[2] - box[0]
    tx = (W - tw) / 2 - box[0]
    ty = int(H * 0.135) - box[1]
    # the marker swipe sits under the headline, as in the video
    bb = d.textbbox((tx, ty), a.headline, font=f)
    sy = ty + (bb[3] - bb[1]) * 0.94
    sh = (bb[3] - bb[1]) * 0.42
    skew = int(W * 0.008)
    V.poly(d, [(bb[0] - W * 0.01, sy + sh), (bb[0] - W * 0.01 + skew, sy),
               (bb[2] + W * 0.01 + skew, sy + 3), (bb[2] + W * 0.01, sy + sh + 3)],
           V.YELLOW + (240,))
    d.text((tx, ty), a.headline, font=f, fill=V.INK)

    # kicker on the cream card at the bottom
    ks = int(W * 0.052)
    kf = V.font(a.fonts, ks)
    kb = d.textbbox((0, 0), a.kicker, font=kf)
    kw = kb[2] - kb[0]
    cw, ch = int(W * 0.80), int(ks * 2.1)
    cx0, cy0 = (W - cw) / 2, H * 0.855
    card = Image.new("RGBA", (cw + 8, ch + 8), (0, 0, 0, 0))
    cd = ImageDraw.Draw(card)
    V.rr(cd, [4, 4, 4 + cw, 4 + ch], int(W * 0.016), fill=V.CARD + (252,),
         outline=(196, 176, 148, 255), width=3)
    img.alpha_composite(card, (int(cx0), int(cy0)))
    d.text((cx0 + (cw - kw) / 2 - kb[0], cy0 + (ch - (kb[3] - kb[1])) / 2 - kb[1]),
           a.kicker, font=kf, fill=V.INK)

    img.convert("RGB").save(a.out, quality=95)
    print(f"[cover] {a.out} {img.size}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
