"""Generate the Arabic voiceover for the product video and write timing.json.

Each scene gets its own clip so the video timeline is derived from real audio lengths
(no eyeballed durations). Clips are concatenated with a small gap into voiceover.wav.

    python3 make_vo.py
"""
import json
import os
import subprocess
import wave

VOICE = os.environ.get("VOICE", "ar-EG-ShakirNeural")
RATE = os.environ.get("RATE", "+4%")
GAP = 0.55          # seconds of silence between scenes

SCENES = [
    ("hook", "عندك فكرة بوت تيليجرام؟"),
    ("problem", "بس كل مرة بتكتب كود، وتدوّر على سيرفر، وتدفع فواتير."),
    ("solution", "المصنع بيعمل ده كله عنك: تفتح البوت، تحط التوكن، والبوت بيشتغل لوحده."),
    ("proof", "مئات البوتات على سيرفر واحد، والبوت بياخد ميجابايتين بس، وكل حاجة مراقبة تلقائيًا."),
    ("admin", "وعندك لوحة أدمن كاملة: إحصائيات، مستخدمين، إذاعة، ونسخ احتياطي يومي."),
    ("cta", "جرّب المصنع دلوقتي. من غير كود، ومن غير سيرفر."),
]


def say(text, path):
    """edge-tts drops the connection under light rate limiting; retry, then switch voice."""
    import time

    voices = [VOICE] + [v for v in ("ar-EG-ShakirNeural", "ar-EG-SalmaNeural") if v != VOICE]
    last = None
    for attempt in range(4):
        voice = voices[attempt % len(voices)]
        try:
            subprocess.run(
                [
                    "python3", "-m", "edge_tts",
                    "--voice", voice,
                    "--rate", RATE,
                    "--text", text,
                    "--write-media", path,
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
            )
            return voice
        except subprocess.CalledProcessError as exc:
            last = exc
            err = (exc.stderr or b"").decode(errors="replace").strip().splitlines()
            print(f"    retry {attempt + 1} ({voice}): {err[-1] if err else exc}")
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"edge-tts failed after 4 attempts: {last}")


def duration(path):
    with wave.open(path) as w:
        return w.getnframes() / w.getframerate()


def to_wav(mp3, wav_path):
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", mp3,
         "-ar", "44100", "-ac", "2", wav_path],
        check=True,
    )


def main():
    os.makedirs("vo", exist_ok=True)
    timing = {"fps": 30, "gap": GAP, "scenes": []}
    concat_list = []
    cursor = 0.0
    for idx, (name, text) in enumerate(SCENES):
        mp3 = f"vo/{idx:02d}_{name}.mp3"
        wav = f"vo/{idx:02d}_{name}.wav"
        # a failed edge-tts run can leave a 0-byte or truncated file: size is the only reliable check
        if not os.path.exists(mp3) or os.path.getsize(mp3) < 4000:
            if os.path.exists(mp3):
                os.remove(mp3)
            say(text, mp3)
        to_wav(mp3, wav)
        d = duration(wav)
        timing["scenes"].append(
            {"id": name, "text": text, "start": round(cursor, 3), "dur": round(d, 3)}
        )
        concat_list.append(wav)
        cursor += d + GAP
        print(f"{name:9s} {d:6.2f}s  start {cursor - d - GAP:6.2f}")

    # concat with gaps
    parts = []
    for wav in concat_list:
        parts.append(wav)
    silence = "vo/_gap.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi",
         "-i", f"anullsrc=r=44100:cl=stereo", "-t", str(GAP), silence],
        check=True,
    )
    with open("vo/_list.txt", "w") as f:
        for i, wav in enumerate(parts):
            f.write(f"file '{os.path.abspath(wav)}'\n")
            if i != len(parts) - 1:
                f.write(f"file '{os.path.abspath(silence)}'\n")
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat",
         "-safe", "0", "-i", "vo/_list.txt", "-ar", "44100", "-ac", "2", "voiceover.wav"],
        check=True,
    )

    total = duration("voiceover.wav")
    timing["total"] = round(total, 3)
    with open("timing.json", "w") as f:
        json.dump(timing, f, ensure_ascii=False, indent=2)
    print(f"voiceover.wav {total:.2f}s total -> timing.json")


if __name__ == "__main__":
    main()
