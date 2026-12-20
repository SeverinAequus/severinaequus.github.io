#!/usr/bin/env python3
"""Make the link-preview pictures (og:image) for each page.

    python3 tools/make_previews.py

Writes assets/img/og/<name>.jpg, 1200x630, the size Facebook, LinkedIn and
most chat apps show best. A page names its picture with `image:` in its
front matter (see _includes/meta.html); pages without one get home.jpg.

- home:   the hero picture of the two books on the desk
- books:  both covers side by side over the hero, blurred and darkened
- youtube, bio: one picture, whole, over a blurred copy of itself
- media, occult, extra, other: the bookshelf (assets/img/shelf, made by
  tools/slice_bookshelf.py) with that page's book pulled up off the shelf
"""
from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter

W, H = 1200, 630
IMG = Path("assets/img")
OUT = IMG / "og"

# Each shelf book's box, as fractions of the shelf picture (the CSS in
# assets/css/site.css; tools/slice_bookshelf.py prints them).
SHELF = {
    "media": (0.07297, 0.06100, 0.13076, 0.85839),
    "occult": (0.21074, 0.13943, 0.12084, 0.77996),
    "love": (0.33859, 0.10131, 0.12843, 0.81808),
    "other": (0.47285, 0.17647, 0.10041, 0.74292),
    "bio": (0.58144, 0.21460, 0.10917, 0.70479),
    "video": (0.69761, 0.16558, 0.10391, 0.75381),
}


def cover(img, w=W, h=H):
    """Scale and centre-crop img to fill w x h."""
    s = max(w / img.width, h / img.height)
    img = img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
    x, y = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((x, y, x + w, y + h))


def contain(img, h):
    return img.resize((round(img.width * h / img.height), h), Image.LANCZOS)


def backdrop(img, dim=0.45):
    bg = cover(img.convert("RGB")).filter(ImageFilter.GaussianBlur(28))
    return ImageEnhance.Brightness(bg).enhance(dim)


def save(img, name):
    OUT.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(OUT / f"{name}.jpg", quality=86, optimize=True, progressive=True)
    print(OUT / f"{name}.jpg")


def shelf(lifted):
    base = Image.open(IMG / "shelf/base.jpg").convert("RGBA")
    bw, bh = base.size
    for key, (x, y, w, h) in SHELF.items():
        book = Image.open(IMG / f"shelf/{key}.webp").convert("RGBA")
        book = book.resize((round(w * bw), round(h * bh)), Image.LANCZOS)
        top = round(y * bh)
        if key == lifted:
            top -= round(0.06 * book.height)
        else:
            rgb = ImageEnhance.Brightness(book.convert("RGB")).enhance(0.62)
            rgb.putalpha(book.getchannel("A"))
            book = rgb
        base.alpha_composite(book, (round(x * bw), top))
    return base.crop((0, 0, W, H)) if bw == W else cover(base)


def main():
    hero = Image.open(IMG / "libri-hero.jpg").convert("RGB")
    save(cover(hero), "home")

    books = backdrop(hero, 0.35)
    covers = [contain(Image.open(IMG / f"liber-{n}.jpg").convert("RGB"), 540) for n in ("luminis", "umbrae")]
    gap = 60
    x = (W - sum(c.width for c in covers) - gap) // 2
    for c in covers:
        books.paste(c, (x, (H - c.height) // 2))
        x += c.width + gap
    save(books, "books")

    for name, src in (("youtube", "videos/light-and-shadow.jpg"), ("bio", "spiritus-in-athanore.jpg")):
        pic = Image.open(IMG / src).convert("RGB")
        out = backdrop(pic)
        fit = contain(pic, H) if pic.width / pic.height <= W / H else pic.resize((W, round(pic.height * W / pic.width)), Image.LANCZOS)
        out.paste(fit, ((W - fit.width) // 2, (H - fit.height) // 2))
        save(out, name)

    for page, key in (("media", "media"), ("occult", "occult"), ("extra", "love"), ("other", "other")):
        save(shelf(key), page)


if __name__ == "__main__":
    main()
