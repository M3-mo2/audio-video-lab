import React, { useMemo } from "react";
import {
  AbsoluteFill,
  Audio,
  interpolate,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { getAudioData, visualizeAudio, useAudioData } from "@remotion/media-utils";

type Props = { audio: string; title: string };

const BARS = 64;

/**
 * The whole visual is a pure function of `frame`:
 *   audio samples -> visualizeAudio() -> bar heights -> SVG geometry.
 * No state accumulates, so any frame can be rendered on any machine.
 */
export const AudioRing: React.FC<Props> = ({ audio, title }) => {
  const frame = useCurrentFrame();
  const { fps, width, height, durationInFrames } = useVideoConfig();
  const audioData = useAudioData(audio);
  const t = frame / fps;

  const bars = useMemo(() => {
    if (!audioData) return new Array(BARS).fill(0);
    const values = visualizeAudio({
      fps,
      frame,
      audioData,
      numberOfSamples: BARS,
      optimizeFor: "speed",
      dataOffsetInSeconds: 0,
    });
    // smooth + perceptual lift
    return values.map((v) => Math.pow(Math.min(1, v * 2.2), 0.72));
  }, [audioData, frame, fps]);

  const energy = bars.reduce((a, b) => a + b, 0) / BARS;
  const cx = width / 2;
  const cy = height / 2;
  const base = Math.min(width, height) * 0.26;
  const maxLen = Math.min(width, height) * 0.17;

  // slow hue drift + brightness from the sound
  const hue = 28 + 210 * Math.min(1, energy * 3.2);
  const progress = frame / durationInFrames;

  return (
    <AbsoluteFill style={{ backgroundColor: "#070A12" }}>
      <Audio src={audio} />
      <AbsoluteFill
        style={{
          background: `radial-gradient(circle at 50% 48%, rgba(30,42,80,0.55) 0%, rgba(5,7,14,1) 62%)`,
        }}
      />
      <svg width={width} height={height} style={{ position: "absolute" }}>
        <defs>
          <filter id="glow" x="-30%" y="-30%" width="160%" height="160%">
            <feGaussianBlur stdDeviation={9} result="b" />
            <feMerge>
              <feMergeNode in="b" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>

        {/* core */}
        <circle
          cx={cx}
          cy={cy}
          r={base * (0.42 + energy * 0.25)}
          fill={`hsl(${hue} 70% 55% / 0.14)`}
          filter="url(#glow)"
        />
        <circle
          cx={cx}
          cy={cy}
          r={base * 0.95}
          fill="none"
          stroke={`hsl(${hue + 160} 60% 78% / 0.55)`}
          strokeWidth={3}
        />

        {/* polar spectrum */}
        {bars.map((v, i) => {
          const ang = (i / BARS) * Math.PI * 2 - Math.PI / 2;
          const r0 = base + 14 + energy * 12;
          const r1 = r0 + maxLen * (0.08 + v);
          return (
            <line
              key={i}
              x1={cx + Math.cos(ang) * r0}
              y1={cy + Math.sin(ang) * r0}
              x2={cx + Math.cos(ang) * r1}
              y2={cy + Math.sin(ang) * r1}
              stroke={`hsl(${hue + (i / BARS) * 40} 78% ${58 + v * 32}% / 0.95)`}
              strokeWidth={5 + v * 9}
              strokeLinecap="round"
              filter="url(#glow)"
            />
          );
        })}

        {/* outward pulse on the beat grid (CSS-only, no timers) */}
        <circle
          cx={cx}
          cy={cy}
          r={base + maxLen * (0.4 + 1.6 * (progress % 0.5) * 2)}
          fill="none"
          stroke={`hsl(${hue} 40% 92% / ${0.22 * (1 - (progress % 0.5) * 2)})`}
          strokeWidth={6}
        />
      </svg>

      <div
        style={{
          position: "absolute",
          left: 72,
          bottom: 96,
          color: "rgba(255,255,255,0.9)",
          fontFamily: "ui-sans-serif, system-ui, sans-serif",
          fontWeight: 700,
          fontSize: 34,
          letterSpacing: 1,
        }}
      >
        {title}
        <div style={{ fontSize: 20, fontWeight: 400, opacity: 0.55, marginTop: 6 }}>
          {`${t.toFixed(2)}s · energy ${energy.toFixed(2)} · remotion`}
        </div>
      </div>
    </AbsoluteFill>
  );
};

export default AudioRing;
