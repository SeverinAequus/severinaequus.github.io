"""Paint the candle flame out of the home-page hero picture.

usage: python tools/unflame_hero.py "<Medieval Books 2.png>" assets/img/libri-hero.jpg compare.png
Needs opencv-python-headless and numpy. The flame position (794, 316) and the
wax-top row (~357) are for that 1586x992 picture; the site lays its own
flickering flame over the wick (see .hero .candle-btn in site.css).
"""
import cv2, numpy as np, sys
s = cv2.imread(sys.argv[1]); h, w = s.shape[:2]
sf = s.astype(np.float32)
yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
# an ellipse round the flame and the brightest of its halo
e = ((xx - 794) / 20) ** 2 + ((yy - 316) / 46) ** 2
hole = (e < 1).astype(np.float32)
known = 1 - cv2.dilate(hole, np.ones((9, 9), np.uint8))
known[354:430, 740:850] = 0           # never borrow the bright wax top
num = cv2.GaussianBlur(sf * known[..., None], (0, 0), 14)
den = cv2.GaussianBlur(known, (0, 0), 14)[..., None]
fill = num / np.maximum(den, 1e-4)
soft = np.clip((3.0 - e) / 2.0, 0, 1)                 # 1 inside, fading out to e = 1.6
soft = cv2.GaussianBlur(soft, (0, 0), 4)
soft[yy >= 357] = 0
band = (yy >= 350) & (yy < 357)
soft[band] *= ((357 - yy[band]) / 7)
out = sf * (1 - soft[..., None]) + fill * soft[..., None]
out = np.clip(out, 0, 255).astype(np.uint8)
cv2.imwrite(sys.argv[2], out, [cv2.IMWRITE_JPEG_QUALITY, 90])
cv2.imwrite(sys.argv[3], np.hstack([s[230:400, 700:890], out[230:400, 700:890]]))
