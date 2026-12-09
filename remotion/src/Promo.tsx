import React from "react";
import {
  AbsoluteFill,
  Audio,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { loadFont } from "@remotion/google-fonts/Cairo";
import timing from "./timing.json";

const { fontFamily } = loadFont("normal", {
  weights: ["400", "700", "900"],
  subsets: ["arabic", "latin"],
});

const INK = "#0A0A0D";
const EMBER = "#E2542B";
const SAFFRON = "#E9A23B";
const CREAM = "#F3EDE4";

type Scene = { id: string; text: string; start: number; dur: number };
const SCENES = timing.scenes as Scene[];
const FPS = timing.fps;

/** Frame range of a scene, including the trailing gap so visuals hold while narration breathes. */
const range = (s: Scene, i: number) => {
  const start = Math.round(s.start * FPS);
  const end =
    i + 1 < SCENES.length ? Math.round(SCENES[i + 1].start * FPS) : Math.round(timing.total * FPS);
  return { start, end };
};

const SceneWrap: React.FC<{
  from: number;
  to: number;
  frame: number;
  children: React.ReactNode;
}> = ({ from, to, frame, children }) => {
  if (frame < from || frame >= to) return null;
  const local = frame - from;
  const len = to - from;
  const inP = interpolate(local, [0, 12], [0, 1], { extrapolateRight: "clamp" });
  const outP = interpolate(local, [len - 10, len], [1, 0], { extrapolateRight: "clamp" });
  const opacity = Math.min(inP, outP);
  const y = interpolate(inP, [0, 1], [34, 0]);
  return (
    <AbsoluteFill style={{ opacity, transform: `translateY(${y}px)` }}>{children}</AbsoluteFill>
  );
};

const Word: React.FC<{ text: string; frame: number; delay: number; size: number; color?: string }> = ({
  text,
  frame,
  delay,
  size,
  color = CREAM,
}) => {
  const s = spring({ frame: frame - delay, fps: FPS, config: { damping: 200, mass: 0.6 } });
  return (
    <span
      style={{
        display: "inline-block",
        transform: `translateY(${interpolate(s, [0, 1], [40, 0])}px) scale(${interpolate(s, [0, 1], [0.94, 1])})`,
        opacity: s,
        color,
        fontSize: size,
        fontWeight: 900,
        lineHeight: 1.25,
      }}
    >
      {text}
    </span>
  );
};

const Hook: React.FC<{ frame: number; text: string }> = ({ frame }) => {
  // Arabic must never be split per word: inline-block spans break the word box at the
  // element boundary and a wrap can cut a word in half. Animate whole LINES instead.
  const lines = [
    { text: "عندك فكرة بوت", color: CREAM, delay: 0 },
    { text: "تيليجرام؟", color: EMBER, delay: 8 },
  ];
  return (
    <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", padding: 80 }}>
      <div style={{ textAlign: "center", direction: "rtl", width: "100%" }}>
        {lines.map((l) => {
          const s = spring({ frame: frame - l.delay, fps: FPS, config: { damping: 200, mass: 0.6 } });
          return (
            <div
              key={l.text}
              style={{
                color: l.color,
                fontSize: 108,
                fontWeight: 900,
                lineHeight: 1.4,
                whiteSpace: "nowrap",
                opacity: s,
                transform: `translateY(${interpolate(s, [0, 1], [44, 0])}px)`,
              }}
            >
              {l.text}
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

const Problem: React.FC<{ frame: number; text: string }> = ({ frame, text }) => {
  const cards = ["كود", "سيرفر", "فواتير"];
  return (
    <AbsoluteFill style={{ justifyContent: "center", padding: 80, direction: "rtl" }}>
      <div style={{ fontSize: 40, color: "rgba(243,237,228,0.55)", marginBottom: 34, fontWeight: 700 }}>
        كل مرة من الأول
      </div>
      {cards.map((c, i) => {
        const s = spring({ frame: frame - 8 - i * 9, fps: FPS, config: { damping: 200 } });
        const strike = interpolate(frame, [40 + i * 6, 52 + i * 6], [0, 1], { extrapolateRight: "clamp" });
        return (
          <div
            key={c}
            style={{
              position: "relative",
              marginBottom: 22,
              padding: "30px 40px",
              borderRadius: 26,
              border: "1px solid rgba(226,84,43,0.35)",
              background: "rgba(226,84,43,0.10)",
              opacity: s,
              transform: `translateX(${interpolate(s, [0, 1], [60, 0])}px)`,
            }}
          >
            <div style={{ fontSize: 64, fontWeight: 900, color: CREAM }}>{c}</div>
            <div
              style={{
                position: "absolute",
                left: 40,
                right: 40,
                top: "54%",
                height: 6,
                borderRadius: 3,
                background: EMBER,
                transform: `scaleX(${strike})`,
                transformOrigin: "right",
              }}
            />
          </div>
        );
      })}
      <div style={{ fontSize: 34, color: "rgba(243,237,228,0.6)", marginTop: 14 }}>{text}</div>
    </AbsoluteFill>
  );
};

const Solution: React.FC<{ frame: number; text: string }> = ({ frame, text }) => {
  const steps = ["افتح المصنع", "اضغط اصنع بوت", "حط التوكن"];
  return (
    <AbsoluteFill style={{ justifyContent: "center", padding: 80, direction: "rtl" }}>
      <div style={{ fontSize: 96, fontWeight: 900, color: EMBER, marginBottom: 20 }}>المصنع</div>
      <div style={{ fontSize: 34, color: "rgba(243,237,228,0.6)", marginBottom: 48, lineHeight: 1.6 }}>
        {text}
      </div>
      {steps.map((s, i) => {
        const p = spring({ frame: frame - 20 - i * 14, fps: FPS, config: { damping: 200 } });
        return (
          <div key={s} style={{ display: "flex", alignItems: "center", gap: 20, opacity: p, marginBottom: 20 }}>
            <div
              style={{
                width: 62,
                height: 62,
                borderRadius: 31,
                background: i === 2 ? SAFFRON : "rgba(243,237,228,0.10)",
                color: i === 2 ? INK : CREAM,
                display: "grid",
                placeItems: "center",
                fontWeight: 900,
                fontSize: 30,
                flex: "0 0 auto",
              }}
            >
              {i + 1}
            </div>
            <div style={{ fontSize: 46, fontWeight: 700, color: CREAM }}>{s}</div>
          </div>
        );
      })}
      <div
        style={{
          marginTop: 30,
          padding: "26px 34px",
          borderRadius: 24,
          background: "rgba(233,162,59,0.14)",
          border: "1px solid rgba(233,162,59,0.4)",
          fontSize: 36,
          fontWeight: 700,
          color: SAFFRON,
          opacity: spring({ frame: frame - 70, fps: FPS, config: { damping: 200 } }),
        }}
      >
        ✅ البوت شغّال — من غير كود
      </div>
    </AbsoluteFill>
  );
};

const Counter: React.FC<{ value: number; suffix?: string; frame: number; delay: number }> = ({
  value,
  suffix = "",
  frame,
  delay,
}) => {
  const p = interpolate(frame, [delay, delay + 34], [0, 1], { extrapolateRight: "clamp" });
  const shown = Math.round(value * (p * p * (3 - 2 * p)));
  return (
    <span style={{ fontVariantNumeric: "tabular-nums" }}>
      {shown}
      {suffix}
    </span>
  );
};

const Proof: React.FC<{ frame: number }> = ({ frame }) => {
  const stats = [
    { v: 100, s: "+", label: "بوت في عملية واحدة" },
    { v: 2, s: " MB", label: "استهلاك البوت الواحد" },
    { v: 24, s: "/7", label: "مراقبة وتنبيهات تلقائية" },
  ];
  return (
    <AbsoluteFill style={{ justifyContent: "center", padding: 80, direction: "rtl" }}>
      {stats.map((st, i) => (
        <div
          key={st.label}
          style={{
            marginBottom: 40,
            opacity: spring({ frame: frame - 6 - i * 12, fps: FPS, config: { damping: 200 } }),
          }}
        >
          <div style={{ fontSize: 110, fontWeight: 900, color: i === 1 ? SAFFRON : CREAM, lineHeight: 1 }}>
            <Counter value={st.v} suffix={st.s} frame={frame} delay={10 + i * 12} />
          </div>
          <div style={{ fontSize: 36, color: "rgba(243,237,228,0.62)", marginTop: 8 }}>{st.label}</div>
        </div>
      ))}
    </AbsoluteFill>
  );
};

const Admin: React.FC<{ frame: number }> = ({ frame }) => {
  const rows = ["المستخدمون", "البوتات", "التنبيهات", "النسخ الاحتياطي"];
  return (
    <AbsoluteFill style={{ justifyContent: "center", padding: 70, direction: "rtl" }}>
      <div style={{ fontSize: 34, color: "rgba(243,237,228,0.55)", marginBottom: 26 }}>لوحة الأدمن</div>
      <div
        style={{
          borderRadius: 34,
          padding: 34,
          background: "rgba(255,255,255,0.045)",
          border: "1px solid rgba(243,237,228,0.14)",
        }}
      >
        {rows.map((r, i) => {
          const w = [86, 64, 42, 74][i];
          const p = spring({ frame: frame - 14 - i * 10, fps: FPS, config: { damping: 200 } });
          return (
            <div key={r} style={{ display: "flex", alignItems: "center", gap: 18, marginBottom: 24, opacity: p }}>
              <div style={{ width: 200, fontSize: 30, fontWeight: 700, color: CREAM }}>{r}</div>
              <div style={{ flex: 1, height: 16, borderRadius: 8, background: "rgba(243,237,228,0.10)" }}>
                <div
                  style={{
                    width: `${w * p}%`,
                    height: "100%",
                    borderRadius: 8,
                    background: i === 2 ? EMBER : SAFFRON,
                  }}
                />
              </div>
            </div>
          );
        })}
        <div style={{ display: "flex", gap: 14, marginTop: 12, flexWrap: "wrap" }}>
          {["إحصائيات", "إذاعة", "تنبيهات", "نسخ احتياطي"].map((b, i) => (
            <div
              key={b}
              style={{
                padding: "16px 26px",
                borderRadius: 18,
                fontSize: 26,
                fontWeight: 700,
                color: i === 0 ? INK : CREAM,
                background: i === 0 ? SAFFRON : "rgba(243,237,228,0.10)",
                opacity: spring({ frame: frame - 50 - i * 5, fps: FPS, config: { damping: 200 } }),
              }}
            >
              {b}
            </div>
          ))}
        </div>
      </div>
    </AbsoluteFill>
  );
};

const Cta: React.FC<{ frame: number }> = ({ frame }) => {
  const pulse = 1 + 0.02 * Math.sin(frame / 6);
  return (
    <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", direction: "rtl", padding: 80 }}>
      <div style={{ fontSize: 108, fontWeight: 900, color: CREAM, textAlign: "center", lineHeight: 1.2 }}>
        جرّب <span style={{ color: EMBER }}>المصنع</span>
      </div>
      <div style={{ fontSize: 36, color: "rgba(243,237,228,0.6)", marginTop: 18, marginBottom: 56 }}>
        من غير كود · من غير سيرفر
      </div>
      <div
        style={{
          padding: "34px 66px",
          borderRadius: 999,
          background: `linear-gradient(180deg, ${SAFFRON}, #D98A22)`,
          color: INK,
          fontSize: 46,
          fontWeight: 900,
          transform: `scale(${pulse})`,
          boxShadow: `0 24px 70px -24px ${SAFFRON}`,
        }}
      >
        @LapsFactory_bot
      </div>
    </AbsoluteFill>
  );
};

export const ProductPromo: React.FC = () => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const progress = frame / durationInFrames;

  const render = (s: Scene, i: number) => {
    const { start, end } = range(s, i);
    const local = frame - start;
    switch (s.id) {
      case "hook":
        return <Hook frame={local} text={s.text} />;
      case "problem":
        return <Problem frame={local} text={s.text} />;
      case "solution":
        return <Solution frame={local} text={s.text} />;
      case "proof":
        return <Proof frame={local} />;
      case "admin":
        return <Admin frame={local} />;
      case "cta":
        return <Cta frame={local} />;
      default:
        return null;
    }
  };

  return (
    <AbsoluteFill style={{ backgroundColor: INK, fontFamily }}>
      <Audio src={staticFile("voiceover.wav")} />
      <Audio src={staticFile("bed.wav")} volume={0.16} />
      {/* ember glow that breathes under everything */}
      <AbsoluteFill
        style={{
          background: `radial-gradient(120% 60% at 50% 108%, rgba(226,84,43,0.35) 0%, rgba(10,10,13,0) 60%),
                       radial-gradient(80% 40% at 50% -6%, rgba(233,162,59,0.16) 0%, rgba(10,10,13,0) 55%)`,
        }}
      />
      {SCENES.map((s, i) => {
        const { start, end } = range(s, i);
        return (
          <SceneWrap key={s.id} from={start} to={end} frame={frame}>
            {render(s, i)}
          </SceneWrap>
        );
      })}
      {/* progress rail */}
      <div style={{ position: "absolute", left: 0, right: 0, bottom: 0, height: 6, background: "rgba(243,237,228,0.10)" }}>
        <div style={{ width: `${progress * 100}%`, height: "100%", background: EMBER }} />
      </div>
      {/* frame-safe margins marker: subtle bottom fade */}
      <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(10,10,13,0.55) 0%, rgba(10,10,13,0) 18%, rgba(10,10,13,0) 82%, rgba(10,10,13,0.6) 100%)" }} />
    </AbsoluteFill>
  );
};

export default ProductPromo;
