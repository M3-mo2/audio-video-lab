"""Audio-reactive music visualizer -> MP4.

Reads features.json + track.wav, renders frames with Pillow, pipes raw RGB into ffmpeg.

Visual language: deep ink field, a polar spectrum ring, a waveform circle, a beat pulse that
expands and fades, particles emitted on onsets, and a hue that follows the spectral centroid.
"""
import json
import math
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 1920, 1080
FPS = 30
CX, CY = W / 2, H / 2
CX, CY = int(CX), int(CY)

FEAT = json.load(open("features.json"))
FRAMES = FEAT["frames"]
DURATION = FEAT["duration"]
BEATS = FEAT["beats"]
ONSETS = FEAT["onsets"]
BPM = FEAT["bpm"]
N = len(FRAMES)

BARS = 64
R_BASE = 300
R_MAX = 190


def hsv_to_rgb(h, s, v):
    h = h % 1.0
    i = int(h * 6)
    f = h * 6 - i
    p, q, t = v * (1 - s), v * (1 - s * f), v * (1 - s * (1 - f))
    i %= 6
    return [
        (v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q)
    ][i]


def make_background():
    """Radial ink gradient + vignette, precomputed once."""
    y, x = np.mgrid[0:H, 0:W]
    dx = (x - CX) / W
    dy = (y - CY) / H
    r = np.sqrt(dx * dx + dy * dy) * 1.9
    r = np.clip(r, 0, 1)
    inner = np.array([13, 19, 34], dtype=np.float32)
    outer = np.array([5, 7, 14], dtype=np.float32)
    grad = inner[None, None, :] * (1 - r[..., None]) + outer[None, None, :] * r[..., None]
    img = Image.fromarray(grad.astype(np.uint8), "RGB")
    # faint grid of dots for texture
    d = ImageDraw.Draw(img, "RGBA")
    step = 48
    for gy in range(0, H, step):
        for gx in range(0, W, step):
            d.ellipse([gx - 1, gy - 1, gx + 1, gy + 1], fill=(255, 255, 255, 12))
    return img


BG = make_background()


def smooth(a, k=3.0):
    """Attack/release smoothing of a band so bars do not jitter."""
    out = np.zeros_like(a)
    state = 0.0
    for i, v in enumerate(a):
        state = state + (v - state) * (0.55 if v > state else 1.0 / k / 2)
        out[i] = state
    return out


SPEC = np.array([f["spec"] for f in FRAMES])
for b in range(SPEC.shape[1]):
    SPEC[:, b] = smooth(SPEC[:, b])

RMS = smooth(np.array([f["rms"] for f in FRAMES]), 2.5)
CENT = np.array([f["centroid"] for f in FRAMES])

# particles: (birth_onset_index keeps them deterministic)
PARTICLES = []
for i, t in enumerate(ONSETS):
    strength = 0.5 + 0.5 * math.sin(i * 2.399)  # deterministic variety
    PARTICLES.append((t, strength, i * 0.61803 % 1.0))


def beat_pulses(t):
    """Return list of (age, strength) for beats in the last 0.9 s."""
    out = []
    for b in BEATS:
        if b <= t < b + 0.9:
            out.append(((t - b) / 0.9, 1.0 - (t - b) / 0.9))
    return out


def render_frame(i):
    t = i / FPS
    spec = SPEC[i]
    rms = float(RMS[i])
    centroid = float(CENT[i])

    # hue: brighter sound -> colder hue; dark -> warm amber
    hue = 0.09 + 0.62 * min(1.0, max(0.0, (centroid - 600) / 4200))
    scale = 1.0 + 0.035 * sum(s for _, s in beat_pulses(t))

    img = BG.copy()
    if abs(scale - 1.0) > 1e-3:
        nw, nh = int(W * scale), int(H * scale)
        img = img.resize((nw, nh), Image.BILINEAR).crop(
            ((nw - W) // 2, (nh - H) // 2, (nw - W) // 2 + W, (nh - H) // 2 + H)
        )

    # --- glow layer (small, blurred, then upscaled: cheap bloom) ---------
    GL = (W // 4, H // 4)
    glow = Image.new("RGB", GL, (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    fx, fy = GL[0] / W, GL[1] / H

    draw = ImageDraw.Draw(img, "RGBA")

    # --- polar spectrum ------------------------------------------------
    for b in range(BARS):
        v = float(spec[b])
        ang = -math.pi / 2 + (b / BARS) * 2 * math.pi
        length = R_MAX * (0.10 + 1.35 * math.sqrt(v))
        r0 = R_BASE + 20 * rms
        x0 = CX + math.cos(ang) * r0
        y0 = CY + math.sin(ang) * r0
        x1 = CX + math.cos(ang) * (r0 + length)
        y1 = CY + math.sin(ang) * (r0 + length)
        wdt = 5 + 10 * v
        c = hsv_to_rgb((hue + 0.10 * (b / BARS)) % 1.0, 0.78, 0.62 + 0.38 * v)
        rgb = tuple(int(255 * x) for x in c)
        draw.line([x0, y0, x1, y1], fill=rgb + (238,), width=int(wdt))
        # mirrored inward bar (dimmer) for density
        inner_len = length * 0.42
        xi = CX + math.cos(ang) * (r0 - 26 - inner_len)
        yi = CY + math.sin(ang) * (r0 - 26 - inner_len)
        draw.line(
            [CX + math.cos(ang) * (r0 - 26), CY + math.sin(ang) * (r0 - 26), xi, yi],
            fill=rgb + (120,),
            width=max(2, int(wdt * 0.55)),
        )
        # glow twin
        gd.line(
            [x0 * fx, y0 * fy, x1 * fx, y1 * fy],
            fill=tuple(int(0.95 * q) for q in rgb),
            width=max(1, int(wdt * fx * 2.0)),
        )

    # --- bass-driven core glow -------------------------------------------
    bass = float(np.mean(spec[:10]))
    core_r = 120 + 90 * bass + 40 * rms
    for k in range(6):
        rr = core_r * (1 - k * 0.13)
        a = int(26 + 34 * bass)
        col = tuple(int(255 * x) for x in hsv_to_rgb((hue + 0.03) % 1.0, 0.5, 1.0))
        draw.ellipse([CX - rr, CY - rr, CX + rr, CY + rr], fill=col + (a,))
        gd.ellipse(
            [(CX - rr) * fx, (CY - rr) * fy, (CX + rr) * fx, (CY + rr) * fy],
            fill=tuple(int(0.8 * q) for q in col),
        )

    # --- waveform circle (rms ring) -------------------------------------
    pts = []
    ring_pts_glow = []
    SEG = 240
    for k in range(SEG + 1):
        ang = -math.pi / 2 + (k / SEG) * 2 * math.pi
        wob = 8 * math.sin(ang * 6 + t * 2.2) + 26 * rms * math.sin(ang * 3 - t * 1.4)
        rad = R_BASE - 26 + wob
        pts.append((CX + math.cos(ang) * rad, CY + math.sin(ang) * rad))
        ring_pts_glow.append((pts[-1][0] * fx, pts[-1][1] * fy))
    ring_col = tuple(int(255 * x) for x in hsv_to_rgb((hue + 0.5) % 1.0, 0.45, 0.95))
    draw.line(pts, fill=ring_col + (190,), width=3, joint="curve")
    gd.line(ring_pts_glow, fill=tuple(int(0.7 * q) for q in ring_col), width=3)

    # --- beat pulse rings ------------------------------------------------
    for age, strength in beat_pulses(t):
        rad = R_BASE - 40 + 620 * (age ** 0.6)
        alpha = int(150 * strength ** 1.6)
        if alpha <= 0:
            continue
        wpx = max(1, int(10 * strength))
        col = tuple(int(255 * x) for x in hsv_to_rgb((hue + 0.02) % 1.0, 0.35, 1.0))
        draw.ellipse(
            [CX - rad, CY - rad, CX + rad, CY + rad], outline=col + (alpha,), width=wpx
        )
        gd.ellipse(
            [(CX - rad) * fx, (CY - rad) * fy, (CX + rad) * fx, (CY + rad) * fy],
            outline=tuple(int(0.8 * q) for q in col),
            width=max(1, int(wpx * fx * 3)),
        )

    # --- particles emitted on onsets -------------------------------------
    for t0, strength, seed in PARTICLES:
        age = t - t0
        if age < 0 or age > 1.6:
            continue
        prog = age / 1.6
        ang = seed * 2 * math.pi + 0.6 * prog
        rad = R_BASE + 60 + 420 * prog * (0.6 + strength)
        x = CX + math.cos(ang) * rad
        y = CY + math.sin(ang) * rad
        r = max(1.0, 7.0 * (1 - prog) * (0.5 + strength))
        alpha = int(220 * (1 - prog) ** 2)
        col = tuple(int(255 * x_) for x_ in hsv_to_rgb((hue + 0.25 * seed) % 1.0, 0.6, 1.0))
        draw.ellipse([x - r, y - r, x + r, y + r], fill=col + (alpha,))

    # --- bloom composite -------------------------------------------------
    glow = glow.filter(ImageFilter.GaussianBlur(radius=7))
    glow = glow.resize((W, H), Image.BICUBIC)
    img = Image.blend(img, Image.new("RGB", (W, H), (0, 0, 0)), 0.0)
    img = Image.eval(img, lambda v: v)  # no-op keeps type
    img = Image.fromarray(
        np.clip(
            np.asarray(img, dtype=np.int16) + np.asarray(glow, dtype=np.int16), 0, 255
        ).astype(np.uint8),
        "RGB",
    )

    # --- type: title + readouts -----------------------------------------
    d2 = ImageDraw.Draw(img, "RGBA")
    try:
        from PIL import ImageFont

        f_big = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34)
        f_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 22)
    except Exception:
        f_big = f_small = None
    d2.text((72, H - 118), "AUDIO REACTIVE / TEST BED", font=f_big, fill=(255, 255, 255, 210))
    d2.text(
        (72, H - 74),
        f"{BPM:.0f} BPM   ·   {int(centroid)} Hz centroid   ·   rms {rms:.2f}",
        font=f_small,
        fill=(255, 255, 255, 120),
    )
    d2.text(
        (W - 72 - 190, H - 96),
        f"{i / FPS:05.2f}s",
        font=f_small,
        fill=(255, 255, 255, 110),
    )
    return img


def main():
    import os

    out = sys.argv[1] if len(sys.argv) > 1 else "out.mp4"
    crf = os.environ.get("CRF", "18")
    preset = os.environ.get("PRESET", "medium")
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-",
        "-i", "track.wav",
        "-c:v", "libx264", "-preset", preset, "-crf", crf, "-pix_fmt", "yuv420p",
        "-profile:v", "high", "-level", "4.2", "-x264-params", "aq-mode=3",
        "-c:a", "aac", "-b:a", "320k", "-shortest", "-movflags", "+faststart",
        out,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    import time

    t0 = time.time()
    for i in range(N):
        proc.stdin.write(render_frame(i).tobytes())
        if i % 60 == 0:
            el = time.time() - t0
            print(f"  frame {i}/{N}  {el:.1f}s  ({i / max(el, 1e-6):.1f} fps)", flush=True)
    proc.stdin.close()
    proc.wait()
    print(f"done -> {out}  frames={N}  {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
