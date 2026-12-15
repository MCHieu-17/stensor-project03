import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { C, FONT_BODY, FONT_MONO, LAYOUT, TYPE, radius, shadow, stroke } from "../theme";

/* ------------------------------------------------------------------ */
/* Motion helpers                                                      */
/* ------------------------------------------------------------------ */

export function useSpringIn(delay = 0, distance = 28) {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const progress = spring({
    frame: frame - delay,
    fps,
    config: { damping: 18, stiffness: 130, mass: 0.6 },
  });
  return {
    // Start slightly visible so a hard cut never flashes an empty frame.
    opacity: Math.min(1, 0.24 + 0.9 * progress),
    transform: `translateY(${(1 - progress) * distance}px)`,
  };
}

export function useFadeIn(delay = 0, duration = 12) {
  const frame = useCurrentFrame();
  const opacity = interpolate(frame - delay, [0, duration], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  return { opacity };
}

/* ------------------------------------------------------------------ */
/* Background                                                          */
/* ------------------------------------------------------------------ */

export const GridBackground: React.FC = () => {
  const size = 60;
  const major = 300;
  return (
    <AbsoluteFill style={{ backgroundColor: C.cream }}>
      <AbsoluteFill
        style={{
          backgroundImage: [
            `linear-gradient(to right, ${C.gridLine} 1px, transparent 1px)`,
            `linear-gradient(to bottom, ${C.gridLine} 1px, transparent 1px)`,
            `linear-gradient(to right, ${C.gridLineMajor} 1px, transparent 1px)`,
            `linear-gradient(to bottom, ${C.gridLineMajor} 1px, transparent 1px)`,
          ].join(", "),
          backgroundSize: `${size}px ${size}px, ${size}px ${size}px, ${major}px ${major}px, ${major}px ${major}px`,
        }}
      />
      <AbsoluteFill
        style={{
          backgroundImage: `radial-gradient(${C.gridLineMajor} 1px, transparent 1px)`,
          backgroundSize: "3px 3px",
          opacity: 0.45,
        }}
      />
      <AbsoluteFill
        style={{
          background: `radial-gradient(120% 70% at 50% 0%, rgba(255,255,255,0.35), transparent 60%)`,
        }}
      />
    </AbsoluteFill>
  );
};

export const CornerBrackets: React.FC = () => {
  const inset = 26;
  const len = 26;
  const color = `color-mix(in srgb, ${C.navy} 45%, transparent)`;
  const corners: React.CSSProperties[] = [
    { top: inset, left: inset },
    { top: inset, right: inset, transform: "scaleX(-1)" },
    { bottom: inset, left: inset, transform: "scaleY(-1)" },
    { bottom: inset, right: inset, transform: "scale(-1,-1)" },
  ];
  return (
    <>
      {corners.map((pos, i) => (
        <div key={i} style={{ position: "absolute", width: len, height: len, ...pos }}>
          <div style={{ position: "absolute", top: 0, left: 0, width: len, height: 2, background: color }} />
          <div style={{ position: "absolute", top: 0, left: 0, width: 2, height: len, background: color }} />
        </div>
      ))}
    </>
  );
};

export const Wordmark: React.FC<{ brand: string }> = ({ brand }) => (
  <div
    style={{
      position: "absolute",
      right: LAYOUT.wordmarkRight,
      bottom: LAYOUT.wordmarkBottom,
      fontFamily: "Poppins, sans-serif",
      fontWeight: 600,
      fontSize: TYPE.wordmark.size,
      letterSpacing: TYPE.wordmark.letterSpacing,
      color: C.navy,
      lineHeight: 1,
    }}
  >
    {brand}
  </div>
);

export const SourceLine: React.FC<{ text?: string; prefix?: string }> = ({
  text,
  prefix = "NGUỒN:",
}) => {
  if (!text) return null;
  return (
    <div
      style={{
        position: "absolute",
        left: LAYOUT.sourceLeft,
        bottom: LAYOUT.sourceBottom,
        maxWidth: LAYOUT.sourceMaxWidth,
        fontFamily: `${FONT_MONO}, monospace`,
        fontWeight: 400,
        fontSize: 22,
        letterSpacing: TYPE.source.letterSpacing,
        color: `color-mix(in srgb, ${C.navy} 62%, transparent)`,
        textTransform: "uppercase",
        whiteSpace: "nowrap",
        overflow: "hidden",
        textOverflow: "ellipsis",
      }}
    >
      <span style={{ color: `color-mix(in srgb, ${C.navy} 40%, transparent)` }}>
        {prefix}{" "}
      </span>
      {text}
    </div>
  );
};

/* ------------------------------------------------------------------ */
/* Primitives                                                          */
/* ------------------------------------------------------------------ */

export const Card: React.FC<{
  children: React.ReactNode;
  style?: React.CSSProperties;
  delay?: number;
  from?: number;
}> = ({ children, style, delay = 0 }) => {
  const anim = useSpringIn(delay);
  return (
    <div
      style={{
        position: "relative",
        background: C.paper,
        border: `${stroke}px solid ${C.navy}`,
        borderRadius: radius,
        boxShadow: shadow,
        ...style,
        ...anim,
      }}
    >
      {children}
    </div>
  );
};

export const Pill: React.FC<{
  children: React.ReactNode;
  tone?: "navy" | "coral" | "teal" | "blue" | "yellow" | "paper";
  style?: React.CSSProperties;
  size?: number;
}> = ({ children, tone = "navy", style, size = 26 }) => {
  const backgrounds: Record<string, string> = {
    navy: C.navy,
    coral: C.coral,
    teal: C.teal,
    blue: C.blue,
    yellow: C.yellow,
    paper: C.paper,
  };
  const isPaper = tone === "paper";
  const isYellow = tone === "yellow";
  return (
    <div
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: 8,
        background: backgrounds[tone],
        color: isPaper || isYellow ? C.navy : C.paper,
        border: isPaper || isYellow ? `2.5px solid ${C.navy}` : "none",
        borderRadius: 999,
        padding: isPaper || isYellow ? "8px 18px" : "9px 20px",
        fontFamily: `${FONT_MONO}, monospace`,
        fontWeight: 500,
        fontSize: size,
        letterSpacing: "0.06em",
        textTransform: "uppercase",
        lineHeight: 1,
        whiteSpace: "nowrap",
        ...style,
      }}
    >
      {children}
    </div>
  );
};

export const MonoLabel: React.FC<{
  children: React.ReactNode;
  size?: number;
  color?: string;
  style?: React.CSSProperties;
}> = ({ children, size = 24, color = C.muted, style }) => (
  <div
    style={{
      fontFamily: `${FONT_MONO}, monospace`,
      fontWeight: 500,
      fontSize: size,
      letterSpacing: "0.08em",
      color,
      textTransform: "uppercase",
      lineHeight: 1.2,
      ...style,
    }}
  >
    {children}
  </div>
);

export const BodyText: React.FC<{
  children: React.ReactNode;
  size?: number;
  weight?: number;
  color?: string;
  style?: React.CSSProperties;
}> = ({ children, size = 32, weight = 600, color = C.navy, style }) => (
  <div
    style={{
      fontFamily: `${FONT_BODY}, sans-serif`,
      fontWeight: weight,
      fontSize: size,
      lineHeight: 1.28,
      color,
      ...style,
    }}
  >
    {children}
  </div>
);

export const Dot: React.FC<{ color: string; size?: number }> = ({ color, size = 14 }) => (
  <span
    style={{
      display: "inline-block",
      width: size,
      height: size,
      borderRadius: size,
      background: color,
    }}
  />
);
