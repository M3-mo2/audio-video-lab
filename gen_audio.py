"""Synthesize a 24 s music bed at 120 BPM (kick, hats, bass, pad) -> WAV.

Used as the test signal for the audio-reactive video pipeline.
"""
import numpy as np
import wave

SR = 44100
BPM = 120.0
BEAT = 60.0 / BPM          # 0.5 s
BARS = 12                  # 12 bars * 4 beats = 48 beats = 24 s
DUR = BARS * 4 * BEAT
N = int(SR * DUR)

rng = np.random.default_rng(7)


def env(n, attack=0.002, decay=8.0):
    t = np.arange(n) / SR
    a = np.minimum(1.0, t / max(attack, 1e-6))
    return a * np.exp(-decay * t)


def kick():
    n = int(0.42 * SR)
    t = np.arange(n) / SR
    f = 120 * np.exp(-9 * t) + 45          # pitch drop 165 -> 45 Hz
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * env(n, 0.001, 7.5)


def hat(decay=48.0):
    n = int(0.12 * SR)
    noise = rng.standard_normal(n)
    noise = np.diff(np.concatenate([[0], noise]))   # crude high-pass
    return noise * env(n, 0.001, decay) * 0.35


def snare():
    n = int(0.25 * SR)
    noise = rng.standard_normal(n)
    body = np.sin(2 * np.pi * 190 * np.arange(n) / SR) * 0.4
    return (noise * 0.6 + body) * env(n, 0.002, 16)


def bass(freq, dur_beats):
    n = int(dur_beats * BEAT * SR)
    t = np.arange(n) / SR
    wave_ = np.sin(2 * np.pi * freq * t) + 0.35 * np.sin(4 * np.pi * freq * t)
    return wave_ * env(n, 0.01, 3.2)


def pad(freqs, dur_beats):
    n = int(dur_beats * BEAT * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for f in freqs:
        for det in (-0.6, 0.0, 0.6):
            out += np.sin(2 * np.pi * (f + det) * t)
    out /= (len(freqs) * 3)
    # slow swell in, gentle out
    swell = np.minimum(1, t / (dur_beats * BEAT * 0.35))
    fade = np.minimum(1, (dur_beats * BEAT - t) / 0.25)
    return out * swell * np.clip(fade, 0, 1) * 0.5


mix = np.zeros(N + int(3 * SR))

# chord progression per bar (Am - F - C - G)
PROG = [
    (55.00, [220.00, 261.63, 329.63]),   # Am
    (43.65, [174.61, 220.00, 261.63]),   # F
    (65.41, [196.00, 261.63, 329.63]),   # C
    (49.00, [196.00, 246.94, 293.66]),   # G
]

def add(sig, at_s, gain=1.0):
    i = int(at_s * SR)
    mix[i:i + len(sig)] += sig * gain

for bar in range(BARS):
    root, chord = PROG[bar % 4]
    bar_t = bar * 4 * BEAT
    # drums: kick on 1 and 3, snare on 2 and 4, hats on 8ths
    for b in range(4):
        t = bar_t + b * BEAT
        if b in (0, 2):
            add(kick(), t, 0.95)
        if b in (1, 3):
            add(snare(), t, 0.42)
        for h in (0.0, 0.5):
            add(hat(38 if h == 0 else 55), t + h * BEAT, 0.5)
    # bass: 8th-note pulse on the root
    for e in range(8):
        add(bass(root * (2 if e % 4 == 3 else 1), 0.5), bar_t + e * BEAT / 2, 0.30)
    # pad: whole bar
    add(pad(chord, 4), bar_t, 0.55)

mix = mix[:N]

# gentle master: soft clip + normalize to -1.5 dBFS
peak = np.max(np.abs(mix)) or 1.0
mix = mix / peak
mix = np.tanh(mix * 1.15) * 0.84

stereo = np.stack([mix, np.roll(mix, int(0.004 * SR))], axis=1)  # tiny width
pcm = (np.clip(stereo, -1, 1) * 32767).astype("<i2")

with wave.open("track.wav", "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())

print("wrote track.wav", round(DUR, 2), "s", SR, "Hz", "peak", round(float(np.max(np.abs(mix))), 3))
