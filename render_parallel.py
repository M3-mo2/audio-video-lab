"""Parallel audio-reactive renderer: frames in a pool, then ffmpeg assembles.

Single-threaded Pillow cannot use a 4-core CI runner; rendering frames in forked workers and
letting ffmpeg read a numbered PNG sequence gives near-linear speedup and keeps frame order exact
(no pipes to interleave).

    python render_parallel.py --crf 12 --preset slow --workers 4 --out master.mp4
"""
import argparse
import json
import math
import multiprocessing as mp
import os
import shutil
import subprocess
import sys
import time

W, H = 1920, 1080
FPS = 30

_FEAT = None
_STATE = None


def _init(mod: str = "render"):
    """Load features once per worker and bind the chosen visual module."""
    global _FEAT, _STATE
    if _FEAT is not None:
        return
    _FEAT = json.load(open("features.json"))
    R = __import__(mod)

    R.FEAT = _FEAT
    R.FRAMES = _FEAT["frames"]
    R.BEATS = _FEAT["beats"]
    R.ONSETS = _FEAT["onsets"]
    R.BPM = _FEAT["bpm"]
    R.N = len(_FEAT["frames"])
    R.BG = R.make_bg() if hasattr(R, "make_bg") else R.make_background()
    _rebuild(R)


def _rebuild(R):
    import numpy as np

    def smooth(a, k=3.0):
        out = np.zeros_like(a)
        state = 0.0
        for i, v in enumerate(a):
            state = state + (v - state) * (0.55 if v > state else 1.0 / k / 2)
            out[i] = state
        return out

    SPEC = np.array([f["spec"] for f in R.FRAMES])
    for b in range(SPEC.shape[1]):
        SPEC[:, b] = smooth(SPEC[:, b])
    R.SPEC = SPEC
    R.RMS = smooth(np.array([f["rms"] for f in R.FRAMES]), 2.5)
    R.CENT = np.array([f["centroid"] for f in R.FRAMES])
    R.PARTICLES = []
    for i, t in enumerate(R.ONSETS):
        strength = 0.5 + 0.5 * math.sin(i * 2.399)
        R.PARTICLES.append((t, strength, i * 0.61803 % 1.0))


_MOD = "render"


def _work(i):
    _init(_MOD)
    R = __import__(_MOD)

    R.render_frame(i).save(f"frames/f_{i:04d}.png", compress_level=1)
    return i


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--crf", default="12")
    ap.add_argument("--preset", default="slow")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2)))
    ap.add_argument("--out", default="master.mp4")
    ap.add_argument("--module", default="render", help="visual module: render | sacred")
    args = ap.parse_args()

    global _MOD, W, H, FPS
    _MOD = args.module
    R = __import__(args.module)
    W, H, FPS = R.W, R.H, R.FPS

    feat = json.load(open("features.json"))
    n = len(feat["frames"])
    shutil.rmtree("frames", ignore_errors=True)
    os.makedirs("frames", exist_ok=True)

    t0 = time.time()
    print(f"rendering {n} frames with {args.workers} workers", flush=True)
    with mp.Pool(args.workers) as pool:
        for done, _ in enumerate(pool.imap_unordered(_work, range(n), chunksize=8), 1):
            if done % 120 == 0:
                el = time.time() - t0
                print(f"  {done}/{n}  {el:.1f}s  {done / el:.1f} fps", flush=True)

    print(f"frames done in {time.time() - t0:.1f}s, encoding", flush=True)
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-framerate", str(FPS), "-i", "frames/f_%04d.png",
        "-i", "track.wav",
        "-c:v", "libx264", "-preset", args.preset, "-crf", args.crf,
        "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.2",
        "-x264-params", "aq-mode=3", "-c:a", "aac", "-b:a", "320k",
        "-shortest", "-movflags", "+faststart", args.out,
    ]
    subprocess.run(cmd, check=True)
    size = os.path.getsize(args.out) / 1e6
    print(f"done -> {args.out}  {size:.1f} MB  total {time.time() - t0:.1f}s")


if __name__ == "__main__":
    sys.exit(main())