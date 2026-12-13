#!/usr/bin/env python3
"""Render the cream card with the Arabic line as a transparent PNG overlay."""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image  # noqa: E402
from pipeline import vector as V  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--line", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--size", default="2160x3840")
    ap.add_argument("--fonts", default="assets/fonts")
    a = ap.parse_args()
    W, H = [int(v) for v in a.size.split("x")]
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    V.card(img, a.fonts, a.line, highlight=None, k=1.0)
    img.save(a.out)
    print(f"[card] {a.out} {img.size}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
