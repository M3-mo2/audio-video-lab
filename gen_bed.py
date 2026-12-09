"""Soft ambient bed under the voiceover: no drums, long fades, -20 dB-ish.

Length follows voiceover.wav so the two always match.
"""
import wave

import numpy as np

SR = 44100

with wave.open("voiceover.wav") as w:
    total = w.getnframes() / w.getframerate()

n = int(SR * total) + SR
t = np.arange(n) / SR

# Am - F - C - G, one chord every 3.2 s, cross-faded
CHORDS = [
    (220.00, 261.63, 329.63),
    (174.61, 220.00, 261.63),
    (261.63, 329.63, 392.00),
    (196.00, 246.94, 293.66),
]
SEG = 3.2
out = np.zeros(n)
for i, chord in enumerate(CHORDS * 40):
    start = i * SEG
    if start * SR > n:
        break
    a = int(start * SR)
    b = min(n, a + int(SEG * SR * 1.6))
    seg_t = np.arange(b - a) / SR
    env = np.minimum(1, seg_t / (SEG * 0.7)) * np.clip((SEG * 1.6 - seg_t) / (SEG * 0.6), 0, 1)
    seg = np.zeros(b - a)
    for f in chord:
        for det in (-0.4, 0.0, 0.4):
            seg += np.sin(2 * np.pi * (f + det) * seg_t)
    out[a:b] += (seg / (len(chord) * 3)) * env

# gentle low-pass (moving average) to soften the sine stack
k = 90
out = np.convolve(out, np.ones(k) / k, mode="same")
out *= 0.35 / (np.max(np.abs(out)) or 1.0)
stereo = np.stack([out, np.roll(out, int(0.011 * SR))], axis=1)
pcm = (np.clip(stereo[:n - 0], -1, 1) * 32767).astype("<i2")

with wave.open("bed.wav", "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())

print(f"bed.wav {total:.2f}s")
