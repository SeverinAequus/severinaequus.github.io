#!/usr/bin/env python3
"""Cut the home page bookshelf picture into a base and one image per book.

    python3 tools/slice_bookshelf.py ~/Downloads/bookshelf-selected-chapters.png assets/img/shelf

Writes base.jpg (the wall, shelf and leaning book, with the six books painted
out) and one <key>.webp per book (the book alone, on transparency). Each book
then sits over the base in its own place and can hop on hover, leaving wall
behind it, not a second copy of itself. Prints the CSS for each book's
position, as percentages of the whole picture, for assets/css/site.css.

BOOKS holds each book's box in the source picture's pixels: left, right
(inclusive) and top; every book stands on the shelf at BOTTOM. A new picture
needs these measured again.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

BOOKS = [  # key, left, right, top
    ("media", 125, 348, 56),
    ("occult", 361, 567, 128),
    ("love", 580, 799, 93),
    ("other", 810, 981, 162),
    ("bio", 996, 1182, 197),
    ("video", 1195, 1372, 152),
]
BOTTOM = 844      # first row of shelf below the books
RADIUS = 10       # rounding of the books' top corners, in source pixels
WIDTH = 1200      # width of the images written, in pixels


def main(src, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    img = Image.open(src).convert("RGB")
    W, H = img.size
    a = np.asarray(img).astype(float)
    base = a.copy()
    rng = np.random.default_rng(1)

    # Paint each book out of the base: every row gets the wall colour from the
    # gaps beside the book, blended across it, smoothed down the column so the
    # gaps' texture doesn't streak, plus the wall's own faint grain.
    for i, (key, x0, x1, top) in enumerate(BOOKS):
        y0, y1 = top - 2, BOTTOM
        left = a[y0:y1, x0 - 8:x0 - 2].mean(axis=1)
        # The last book has the leaning one on its right; use the left gap only.
        right = left if i == len(BOOKS) - 1 else a[y0:y1, x1 + 3:x1 + 9].mean(axis=1)
        k = np.ones(15) / 15
        smooth = lambda c: np.stack([np.convolve(np.pad(c[:, j], 7, mode="edge"), k, "valid") for j in range(3)], axis=1)
        left, right = smooth(left), smooth(right)
        t = np.linspace(0, 1, x1 - x0 + 5)[None, :, None]
        fill = left[:, None, :] * (1 - t) + right[:, None, :] * t
        fill += rng.normal(0, 1.5, fill.shape)
        base[y0:y1, x0 - 2:x1 + 3] = fill

    scale = WIDTH / W
    size = (WIDTH, round(H * scale))
    Image.fromarray(base.clip(0, 255).astype("uint8")).resize(size, Image.LANCZOS).save(
        out / "base.jpg", quality=85, optimize=True, progressive=True)

    print(f"/* bookshelf: {size[0]}x{size[1]} */")
    for key, x0, x1, top in BOOKS:
        box = (x0, top, x1 + 1, BOTTOM)
        book = img.crop(box).convert("RGBA")
        w, h = book.size
        # Round the top corners (drawn 4x and shrunk, for smooth edges).
        m = Image.new("L", (w * 4, (h + RADIUS) * 4), 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, w * 4 - 1, (h + RADIUS) * 4), RADIUS * 4, fill=255)
        book.putalpha(m.resize((w, h + RADIUS), Image.LANCZOS).crop((0, 0, w, h)))
        book.resize((round(w * scale), round(h * scale)), Image.LANCZOS).save(
            out / f"{key}.webp", quality=88, method=6)
        pct = lambda v, total: f"{100 * v / total:.3f}%"
        print(f".shelf .s-{key} {{ left: {pct(x0, W)}; top: {pct(top, H)}; "
              f"width: {pct(w, W)}; height: {pct(h, H)}; }}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
