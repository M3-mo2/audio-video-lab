"""Sacred recitation visualiser: Islamic geometry, gold on deep indigo, restrained motion.

Exposes the same interface as render.py (W, H, FPS, FEAT/FRAMES/BEATS/ONSETS/BPM/N, render_frame)
so render_parallel.py can drive either module.

    python render_parallel.py --module sacred --crf 12 --workers 4 --out sacred.mp4
"""
import json
import math
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

try:
    import arabic_reshaper
    from bidi.algorithm import get_display

    HAVE_AR = True
except Exception:  # noqa: BLE001
    HAVE_AR = False

W, H = 1080, 1920
FPS = 30
CX, CY = W // 2, int(H * 0.46)

FEAT = json.load(open("features.json"))
FRAMES = FEAT["frames"]
DURATION = FEAT["duration"]
BEATS = FEAT["beats"]
ONSETS = FEAT["onsets"]
BPM = FEAT["bpm"]
N = len(FRAMES)

TITLE = "\u0633\u0648\u0631\u0629 \u0627\u0644\u0637\u0648\u0631"
RECITER = "\u0627\u0644\u0642\u0627\u0631\u0626: \u0633\u064a\u062f \u0639\u0628\u062f \u0627\u0644\u0631\u0632\u0627\u0642"
NUMERAL = "\u0665\u0662"          # 52 in Arabic-Indic digits

GOLD = (232, 192, 120)
GOLD_DIM = (168, 132, 74)
CREAM = (245, 238, 222)

FONT_DIR = "fonts"


def ar(text: str) -> str:
    if not HAVE_AR:
        return text
    return get_display(arabic_reshaper.reshape(text))


def font(name: str, size: int):
    try:
        return ImageFont.truetype(f"{FONT_DIR}/{name}", size)
    except Exception:  # noqa: BLE001
        return ImageFont.load_default()


def star_points(cx, cy, r, points=8, inner=0.62, rot=0.0):
    pts = []
    for i in range(points * 2):
        ang = rot - math.pi / 2 + i * math.pi / points
        rad = r if i % 2 == 0 else r * inner
        pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
    return pts


def smooth(a, k=3.0):
    out = np.zeros_like(a)
    state = 0.0
    for i, v in enumerate(a):
        state = state + (v - state) * (0.45 if v > state else 1.0 / k / 2)
        out[i] = state
    return out


RMS = smooth(np.array([f["rms"] for f in FRAMES]), 4.0)
BASS = smooth(np.array([f["bass"] for f in FRAMES]), 4.0)
SPEC = np.array([f["spec"] for f in FRAMES])
for b in range(SPEC.shape[1]):
    SPEC[:, b] = smooth(SPEC[:, b], 5.0)
CENT = np.array([f["centroid"] for f in FRAMES])


def make_bg():
    y, x = np.mgrid[0:H, 0:W]
    dx = (x - CX) / W
    dy = (y - CY) / H
    r = np.clip(np.sqrt(dx * dx + dy * dy) * 1.8, 0, 1)
    inner = np.array([17, 24, 48], dtype=np.float32)
    outer = np.array([4, 5, 12], dtype=np.float32)
    grad = inner[None, None, :] * (1 - r[..., None] ** 1.4) + outer[None, None, :] * (r[..., None] ** 1.4)
    img = Image.fromarray(grad.astype(np.uint8), "RGB")
    d = ImageDraw.Draw(img, "RGBA")
    rng = np.random.default_rng(11)
    for _ in range(340):
        sx, sy = rng.integers(0, W), rng.integers(0, H)
        a = int(rng.integers(10, 42))
        rr = float(rng.uniform(0.6, 1.8))
        d.ellipse([sx - rr, sy - rr, sx + rr, sy + rr], fill=(255, 240, 210, a))
    return img


BG = make_bg()
GLW, GLH = W // 3, H // 3


def render_frame(i):
    t = i / FPS
    rms = float(RMS[i])
    bass = float(BASS[i])
    spec = SPEC[i]
    cent = float(CENT[i])

    img = BG.copy()
    glow = Image.new("RGB", (GLW, GLH), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    fx, fy = GLW / W, GLH / H
    d = ImageDraw.Draw(img, "RGBA")

    # global fade in / out
    fade = min(1.0, t / 1.6, max(0.0, (DURATION - t) / 2.0))
    fade = max(0.0, fade)

    # --- outer rotating ring of 48 ticks (very slow) ---------------------
    rot = t * 0.055
    r_outer = 340 + 26 * rms
    for k in range(48):
        ang = rot + k * (2 * math.pi / 48)
        r0 = r_outer
        r1 = r_outer + (26 if k % 6 == 0 else 13) + 16 * float(spec[min(63, k)])
        a = 120 if k % 6 == 0 else 60
        d.line(
            [CX + math.cos(ang) * r0, CY + math.sin(ang) * r0,
             CX + math.cos(ang) * r1, CY + math.sin(ang) * r1],
            fill=GOLD + (int(a * fade),),
            width=2 if k % 6 == 0 else 1,
        )

    # --- 8-point star (Rub el Hizb): two rotated squares -----------------
    r_star = 250 + 30 * bass
    for sq_rot in (0.0, math.pi / 4):
        pts = []
        for k in range(4):
            ang = rot * 1.6 + sq_rot + k * (math.pi / 2)
            pts.append((CX + math.cos(ang) * r_star, CY + math.sin(ang) * r_star))
        pts.append(pts[0])
        d.line(pts, fill=GOLD + (int(210 * fade),), width=3, joint="curve")
        gd.line([(px * fx, py * fy) for px, py in pts], fill=GOLD, width=3)

    # --- inner rosette: 16 petals from the spectrum ----------------------
    for k in range(16):
        v = float(spec[8 + k * 3]) if 8 + k * 3 < 64 else 0.0
        ang = -rot * 2.2 + k * (2 * math.pi / 16)
        r0 = 120
        r1 = 120 + 95 * (0.25 + 0.95 * math.sqrt(max(0.0, v)))
        d.line(
            [CX + math.cos(ang) * r0, CY + math.sin(ang) * r0,
             CX + math.cos(ang) * r1, CY + math.sin(ang) * r1],
            fill=(CREAM[0], CREAM[1], CREAM[2], int(120 * fade)),
            width=3,
        )

    # --- breathing core --------------------------------------------------
    core = 46 + 26 * rms
    for k in range(5):
        rr = core * (1 - k * 0.16)
        d.ellipse(
            [CX - rr, CY - rr, CX + rr, CY + rr],
            fill=GOLD + (int((10 + 10 * k) * fade),),
        )
    gd.ellipse([(CX - core) * fx, (CY - core) * fy, (CX + core) * fx, (CY + core) * fy], fill=GOLD)

    # --- concentric hairlines -------------------------------------------
    for ring_r, a in ((r_star * 1.16, 40), (r_star * 1.3, 26)):
        d.ellipse(
            [CX - ring_r, CY - ring_r, CX + ring_r, CY + ring_r],
            outline=GOLD_DIM + (int(a * fade),),
            width=1,
        )

    # --- waveform ribbon near the bottom ---------------------------------
    base_y = int(H * 0.80)
    pts = []
    seg = 96
    for k in range(seg + 1):
        x = 90 + (W - 180) * k / seg
        amp = float(spec[min(63, int(k * 63 / seg))])
        y = base_y - 46 * (amp ** 0.8) * math.sin(k * 0.55 + t * 1.2)
        pts.append((x, y))
    d.line(pts, fill=GOLD + (int(150 * fade),), width=3, joint="curve")
    gd.line([(px * fx, py * fy) for px, py in pts], fill=GOLD, width=2)

    # --- bloom ------------------------------------------------------------
    glow = glow.filter(ImageFilter.GaussianBlur(radius=9))
    glow = glow.resize((W, H), Image.BICUBIC)
    img = Image.fromarray(
        np.clip(np.asarray(img, np.int16) + np.asarray(glow, np.int16) * 0.55, 0, 255).astype(np.uint8),
        "RGB",
    )

    # --- type -------------------------------------------------------------
    d2 = ImageDraw.Draw(img, "RGBA")
    f_title = font("Amiri-Bold.ttf", 92)
    f_rec = font("Amiri-Regular.ttf", 40)
    f_num = font("Amiri-Bold.ttf", 54)

    title = ar(TITLE)
    tw = d2.textlength(title, font=f_title)
    d2.text(((W - tw) / 2, 150), title, font=f_title, fill=CREAM + (int(238 * fade),))

    rec = ar(RECITER)
    rw = d2.textlength(rec, font=f_rec)
    d2.text(((W - rw) / 2, 268), rec, font=f_rec, fill=GOLD_DIM + (int(210 * fade),))

    # ornamental divider
    d2.line([(CX - 150, 330), (CX + 150, 330)], fill=GOLD_DIM + (int(120 * fade),), width=2)
    d2.ellipse([CX - 5, 325, CX + 5, 335], fill=GOLD + (int(200 * fade),))

    num = ar(NUMERAL)
    nw = d2.textlength(num, font=f_num)
    d2.text(((W - nw) / 2, H - 250), num, font=f_num, fill=GOLD_DIM + (int(170 * fade),))

    f_small = font("Amiri-Regular.ttf", 30)
    note = ar("\u0627\u0644\u0645\u0635\u062f\u0631: archive.org \u00b7 \u0627\u0644\u0645\u0644\u0643\u064a\u0629 \u0627\u0644\u0639\u0627\u0645\u0629")
    nw2 = d2.textlength(note, font=f_small)
    d2.text(((W - nw2) / 2, H - 120), note, font=f_small, fill=(150, 140, 125, int(150 * fade)))

    return img


def main():
    import os

    out = sys.argv[1] if len(sys.argv) > 1 else "sacred.mp4"
    crf = os.environ.get("CRF", "12")
    preset = os.environ.get("PRESET", "slow")
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-", "-i", "track.wav",
        "-c:v", "libx264", "-preset", preset, "-crf", crf, "-pix_fmt", "yuv420p",
        "-profile:v", "high", "-level", "4.2",
        "-c:a", "aac", "-b:a", "320k", "-shortest", "-movflags", "+faststart", out,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    import time

    t0 = time.time()
    for i in range(N):
        proc.stdin.write(render_frame(i).tobytes())
        if i % 120 == 0:
            print(f"  {i}/{N}  {time.time() - t0:.1f}s", flush=True)
    proc.stdin.close()
    proc.wait()
    print(f"done -> {out}")


if __name__ == "__main__":
    main()
