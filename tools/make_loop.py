"""Cut one short silent loop per city for the front page and the city pages.

Each shot is either a stretch of real footage ("v", file, start) or a photograph with a slow camera move
("p", file, from, to), where from and to are (zoom, x, y) and x, y run from 0 to 1.
Usage: python tools/make_loop.py <folder with the footage> [city ...]
"""
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
W, H, FPS, FADE = 1280, 720, 25, 18
P = ROOT / "assets/photos"
SHOTS = {
    "bangkok": [("v", "b-temple/3.mp4", 11, 6), ("v", "b-river/2.mp4", 0.2, 4)],
    "phuket": [("p", "see-phuket-james-bond.jpg", (1.02, .5, .6), (1.2, .55, .5), 4.5), ("p", "see-phuket-hills.jpg", (1.22, .35, .5), (1.05, .5, .5), 4.5), ("p", "city-phuket.jpg", (1.05, .5, .4), (1.22, .45, .6), 4.5)],
    "koh-samui": [("p", "see-samui-ang-thong.jpg", (1.25, .3, .4), (1.05, .5, .5), 5), ("p", "city-koh-samui.jpg", (1.05, .5, .6), (1.2, .6, .6), 4.5), ("p", "see-samui-plai-laem.jpg", (1.2, .3, .5), (1.2, .7, .5), 4.5)],
    "pattaya": [("v", "pattaya/3.mp4", 4, 5), ("p", "see-pattaya-koh-larn.jpg", (1.05, .5, .55), (1.22, .55, .7), 4.5), ("p", "see-pattaya-sanctuary.jpg", (1.22, .5, .35), (1.04, .5, .5), 4.5)],
    "chiang-mai": [("p", "see-chiang-mai-lanterns.jpg", (1.0, .5, .5), (1.28, .5, .62), 5), ("p", "city-chiang-mai.jpg", (1.2, .5, .3), (1.04, .5, .5), 4.5), ("p", "see-chiang-mai-market.jpg", (1.03, .5, .5), (1.2, .45, .45), 4.5)],
    "krabi": [("v", "krabi/2.mp4", 1, 5.5), ("v", "krabi2/2.mp4", 2, 5.5)],
    "hua-hin": [("p", "see-hua-hin-cave.jpg", (1.02, .5, .5), (1.25, .62, .55), 5), ("p", "hua-hin-beach.jpg", (1.2, .3, .6), (1.15, .7, .6), 4.5), ("p", "see-hua-hin-pavilion.jpg", (1.22, .5, .7), (1.03, .5, .5), 4.5)],
}


def footage(folder, name, start, seconds):
    cap = cv2.VideoCapture(str(folder / name))
    cap.set(cv2.CAP_PROP_POS_MSEC, start * 1000)
    out = []
    while len(out) < seconds * FPS:
        ok, f = cap.read()
        if not ok:
            break
        out.append(cv2.resize(f, (W, H)))
    return out


def move(name, a, b, seconds):
    src = cv2.imread(str(P / name))
    h, w = src.shape[:2]
    base = max(W / w, H / h)
    n = int(seconds * FPS)
    for i in range(n):
        t = i / (n - 1)
        z, x, y = (a[k] + (b[k] - a[k]) * t for k in range(3))
        s = base * z
        yield cv2.warpAffine(src, np.float32([[s, 0, -x * (w * s - W)], [0, s, -y * (h * s - H)]]), (W, H), flags=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)


def build(city, folder):
    shots = [footage(folder, *s[1:]) if s[0] == "v" else list(move(*s[1:])) for s in SHOTS[city]]
    out = []
    # Every shot melts into the next, and the last melts into the first, so the loop has no visible join.
    for k, shot in enumerate(shots):
        nxt = shots[(k + 1) % len(shots)]
        out += shot[FADE:-FADE]
        out += [cv2.addWeighted(shot[-FADE + i], 1 - (i + 1) / (FADE + 1), nxt[i], (i + 1) / (FADE + 1), 0) for i in range(FADE)]
    raw = b"".join(f.tobytes() for f in out)
    dest = ROOT / "assets/video"
    dest.mkdir(exist_ok=True)
    for tail, size, crf in (("", "1280:720", "31"), ("-small", "854:480", "31")):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-vf", f"scale={size}", "-an",
                        "-c:v", "libx264", "-preset", "slow", "-crf", crf, "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(dest / f"{city}{tail}.mp4")], input=raw, check=True)
    cv2.imwrite(str(P / f"loop-{city}.jpg"), out[0], [cv2.IMWRITE_JPEG_QUALITY, 84])
    print(city, round(len(out) / FPS, 1), "s", *[f"{f.stat().st_size // 1024} KB" for f in sorted(dest.glob(city + "*.mp4"))])


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    for c in sys.argv[2:] or SHOTS:
        build(c, folder)
