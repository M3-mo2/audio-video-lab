"""Audio feature extraction for the audio-reactive renderer.

Outputs features.json:
  fps, duration, bpm, beats[], onsets[], frames[{rms,bass,low,mid,high,air,centroid,flux}]
Everything is normalized to 0..1 except centroid (Hz) and beats (seconds).
"""
import json

import numpy as np
import scipy.io.wavfile as wavfile
from scipy import signal

SRC = "track.wav"
OUT = "features.json"
FPS = 30

sr, data = wavfile.read(SRC)
if data.ndim > 1:
    data = data.mean(axis=1)
data = data.astype(np.float32) / 32768.0
duration = len(data) / sr

# --- STFT ---------------------------------------------------------------
n_fft = 2048
hop = int(round(sr / FPS))          # one frame per video frame
freqs, times, spec = signal.stft(
    data, fs=sr, nperseg=n_fft, noverlap=n_fft - hop, boundary=None, padded=False
)
mag = np.abs(spec)                   # (bins, frames)
n_frames = mag.shape[1]

print(f"audio {duration:.2f}s  stft frames={n_frames}  hop={hop}  freq_bins={mag.shape[0]}")


def band(lo, hi):
    idx = np.where((freqs >= lo) & (freqs < hi))[0]
    return mag[idx].mean(axis=0) if len(idx) else np.zeros(n_frames)


bands = {
    "bass": band(20, 140),
    "low": band(140, 400),
    "mid": band(400, 2000),
    "high": band(2000, 8000),
    "air": band(8000, 16000),
}

# RMS per frame (from the time domain, exact window alignment)
rms = np.array(
    [
        float(np.sqrt(np.mean(data[i * hop:i * hop + n_fft] ** 2)))
        for i in range(n_frames)
    ]
)

# spectral centroid (brightness, Hz)
centroid = (freqs[:, None] * mag).sum(axis=0) / (mag.sum(axis=0) + 1e-9)

# spectral flux -> onset strength
flux = np.zeros(n_frames)
flux[1:] = np.maximum(0, np.diff(mag, axis=1)).sum(axis=0)

# --- tempo + beats ------------------------------------------------------
env = flux.copy()
env = env - env.mean()
ac = np.correlate(env, env, mode="full")[len(env) - 1:]
min_lag = int(FPS * 60 / 200)   # 200 BPM
max_lag = int(FPS * 60 / 60)    # 60 BPM
seg = ac[min_lag:max_lag]
lag = min_lag + int(np.argmax(seg))
bpm = 60.0 * FPS / lag
print(f"tempo estimate: {bpm:.1f} BPM (lag {lag} frames)")

# peak-pick onsets on the flux envelope
peaks, props = signal.find_peaks(flux, distance=int(FPS * 60 / bpm / 2.2), prominence=flux.std())
onsets = [round(float(p) / FPS, 4) for p in peaks]

# grid the beats from the strongest onset
if len(peaks):
    first = float(peaks[0]) / FPS
    step = 60.0 / bpm
    beats = []
    t = first
    while t < duration:
        beats.append(round(t, 4))
        t += step
else:
    beats = []


def norm(a, p=99.0):
    hi = np.percentile(a, p) or 1.0
    return np.clip(a / hi, 0, 1)


frames = []
log_edges = np.geomspace(40, 15000, 65)   # 64 log-spaced bands
band_idx = [
    np.where((freqs >= log_edges[i]) & (freqs < log_edges[i + 1]))[0]
    for i in range(64)
]
spec_norm = np.zeros((64, n_frames))
for b, idx in enumerate(band_idx):
    if len(idx):
        spec_norm[b] = mag[idx].mean(axis=0)
spec_norm = np.clip(spec_norm / (np.percentile(spec_norm, 99) or 1.0), 0, 1)

for i in range(n_frames):
    frames.append(
        {
            "rms": round(float(norm(rms)[i]), 4),
            "bass": round(float(norm(bands["bass"])[i]), 4),
            "low": round(float(norm(bands["low"])[i]), 4),
            "mid": round(float(norm(bands["mid"])[i]), 4),
            "high": round(float(norm(bands["high"])[i]), 4),
            "air": round(float(norm(bands["air"])[i]), 4),
            "centroid": round(float(centroid[i]), 1),
            "flux": round(float(norm(flux)[i]), 4),
            "spec": [round(float(v), 3) for v in spec_norm[:, i]],
        }
    )

payload = {
    "fps": FPS,
    "duration": round(duration, 4),
    "sr": sr,
    "bpm": round(float(bpm), 2),
    "frames": frames,
    "beats": beats,
    "onsets": onsets,
}
with open(OUT, "w") as f:
    json.dump(payload, f)

print(
    f"wrote {OUT}: {n_frames} frames, {len(beats)} beats, {len(onsets)} onsets, "
    f"mean rms {np.mean(rms):.3f}, centroid {np.mean(centroid):.0f} Hz"
)
