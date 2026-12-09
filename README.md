# Video Lab — audio-reactive video from code

Goal: given any audio file, produce a video whose visuals are driven by that audio (beats, onsets,
spectrum, brightness). No editing software, no manual keyframes — everything is code, so a new sound
means one command.

## Framework landscape (checked October 2026)

| Tool | Model | Headless render | Audio sync | Verdict |
| --- | --- | --- | --- | --- |
| **Remotion** 4.0.538 | React component per frame, `useCurrentFrame()` | First-class (`@remotion/renderer`, Lambda, Node/Bun) | `@remotion/media-utils` (`getAudioData`, `visualizeAudio`) | **Primary choice** — deterministic frames, web styling (CSS/SVG/WebGL), parallel renders |
| Motion Canvas 3.17.2 | Generator functions (`yield*`) + editor | Not built in | Waveform in editor timeline | Stale: last release Dec 2024; forks (Canvas Commons, Revideo) carry it |
| Manim CE 0.22 | Python + LaTeX mobjects | Local CLI → ffmpeg | Manual | Great for maths/equations, wrong tool for music visuals |
| Python + NumPy/Pillow/ffmpeg | Frames as arrays, piped to ffmpeg | Trivial, no browser | Roll your own (scipy STFT) | **Used here as the fast lane** — no Chrome, works on any box, full control |

Licence note: Remotion is source-available; free for individuals and companies up to 3 people,
otherwise a paid company licence. Everything else here is MIT.

## What is installed on the lab host (`10.19.184.7`, `~/video-lab`)

```
~/bin/ffmpeg, ~/bin/ffprobe      static build 7.0.2 (apt is broken on this image)
numpy 2.5.5, scipy 1.18.1, Pillow 13.0.0     (pip --break-system-packages)
node 24.23.0
playwright chromium 1255         reuseable as Remotion's --browser-executable
```

## Pipeline (Python lane — proven)

```
gen_audio.py   -> track.wav        # test signal: 24 s, 120 BPM, kick/hats/bass/pad
analyze.py     -> features.json    # per-frame: rms, 5 bands, 64-bin log spectrum, centroid, flux
                                  # + global: bpm, beat grid, onsets (all at 30 fps)
render.py      -> out.mp4          # Pillow frames piped as raw RGB into ffmpeg + aac mux
```

`analyze.py` details that matter:
- STFT `n_fft=2048`, hop = `sr/fps` so **one analysis frame per video frame** (no resampling drift).
- Tempo by autocorrelating the spectral-flux envelope (60–200 BPM search), beats gridded from the
  strongest onset, onsets by `find_peaks` on the flux with a tempo-scaled minimum distance.
- Everything normalised to 0..1 by the 99th percentile so one loud peak cannot flatten the rest.

`render.py` visual language:
- polar spectrum, 64 log-spaced bars, `sqrt` lift so quiet bands still read;
- mirrored inward bars + a bass-driven core glow for density;
- rms ring with slow wobble (no jitter, values pre-smoothed with attack/release);
- beat pulse rings expanding 0→620 px over 0.9 s;
- particles emitted on onsets, radial drift with fading alpha;
- hue driven by spectral centroid (dark→warm, bright→cool), bloom via a quarter-res blurred layer;
- camera micro-zoom (1.035) on beats.

## Using a new sound

```bash
cd ~/video-lab
cp /path/to/song.mp3 track.wav          # or: ffmpeg -i song.mp3 -ac 1 -ar 44100 track.wav
python3 analyze.py                      # prints BPM, beat count, onsets
python3 render.py out.mp4               # 719 frames ≈ 1–2 min on 2 vCPU
```

## Remotion lane (for design-heavy work)

`remotion/` holds a scaffold: `src/Root.tsx` (1920×1080 and 1080×1920 compositions) and
`src/AudioRing.tsx`, which reads the audio with `useAudioData` + `visualizeAudio` and draws the same
idea in SVG. Render with the Playwright Chromium already on the box:

```bash
cd ~/video-lab/remotion
npm install
cp ../track.wav public/track.wav
npx remotion render AudioRing out/audio-ring.mp4 \
  --browser-executable=$(ls ~/.cache/ms-playwright/chromium-*/chrome-linux64/chrome | head -1)
```

## Host limits learned the hard way

- The shell slice caps at **300 pids** (`system.slice/zerops-zembed.service/pids.max`); one Chrome is
  ~40 threads. Never run two Lighthouse/Chrome jobs at once on this box.
- `apt-get install` fails (404 on libsndfile) — use static ffmpeg + pip.
- `python3-venv` has no `ensurepip`; use `pip install --target ./.deps` or `--break-system-packages`.
