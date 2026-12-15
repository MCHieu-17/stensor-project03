/** Layouts built around movement: little text, everything lands in step with the voice. */
import React from "react";
import { useCurrentFrame } from "remotion";
import type { Scene } from "../types";
import { C, FONT_BODY, FONT_MONO, MOTION, radius, shadow, stroke } from "../theme";
import { BodyText, Card, MonoLabel, Pill } from "../components/parts";
import { useShot } from "../components/shot-context";
import { Illustration } from "../illustrations";
import { ENTER, EMPHASIS, EMPHASIS_FRAMES, LOOP, clamp01, countValue, drawOffset, mergeLooks, typedText, type EnterName, type Look } from "../motion";

const CONTENT_WIDTH = 952;
const CONTENT_HEIGHT = 1000;

/** The frame at which item ``i`` of ``n`` lands: evenly spread over most of the shot, never too fast or too slow. */
export function beatFrame(i: number, n: number, shotFrames: number): number {
  const lead = 6;
  const gap = Math.min(MOTION.beatMaxFrames, Math.max(MOTION.beatMinFrames, (shotFrames * 0.7 - lead) / Math.max(1, n)));
  return Math.round(lead + i * gap);
}

/** 0..1 progress of something that starts at ``at`` and takes ``frames``. */
function since(frame: number, at: number, frames: number = MOTION.enterFrames): number {
  return clamp01((frame - at) / frames);
}

const TONE: Record<string, string> = {
  navy: C.navy,
  coral: C.coral,
  sky: C.sky,
  paper: C.paper,
  yellow: C.yellow,
  teal: C.teal,
  red: C.red,
};

/* ------------------------------------------------------------------ kineticText */

type KineticText = Extract<Scene, { layout: "kineticText" }>;
const kineticSize = (text: string): number => (text.length <= 8 ? 170 : text.length <= 14 ? 124 : text.length <= 20 ? 92 : 68);

export const KineticTextScene: React.FC<{ scene: KineticText }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const shot = useShot();
  const enter: EnterName = scene.enter ?? shot.defaultEnter ?? "pop";
  const n = scene.lines.length;
  return (
    <div style={{ height: CONTENT_HEIGHT - 80, display: "flex", flexDirection: "column", justifyContent: "center", alignItems: "center", gap: 18 }}>
      {scene.lines.map((line, i) => {
        const at = beatFrame(i, n, shot.shotFrames);
        const p = since(frame, at);
        const accent = scene.accent === i;
        const settle = accent && frame > at + MOTION.enterFrames ? EMPHASIS.pulse(since(frame, at + MOTION.enterFrames, EMPHASIS_FRAMES), C.coral) : null;
        const shown = enter === "typewriter" ? typedText(line, p) : line;
        return (
          <div key={i} style={{ position: "relative", ...mergeLooks(ENTER[enter](p), settle) }}>
            <div
              style={{
                fontFamily: `${FONT_BODY}, sans-serif`,
                fontWeight: 800,
                fontSize: kineticSize(line),
                lineHeight: 1.02,
                letterSpacing: "-0.03em",
                textAlign: "center",
                color: accent ? C.coral : C.navy,
                maxWidth: CONTENT_WIDTH,
              }}
            >
              {shown || " "}
            </div>
            {accent ? (
              <div
                style={{
                  height: 12,
                  marginTop: 8,
                  borderRadius: 8,
                  background: C.yellow,
                  border: `3px solid ${C.navy}`,
                  width: `${(EMPHASIS.underline(since(frame, at + 6, 16), C.coral).underline ?? 0) * 100}%`,
                }}
              />
            ) : null}
          </div>
        );
      })}
      {scene.note ? (
        <div style={{ marginTop: 30, opacity: since(frame, beatFrame(n, n, shot.shotFrames)) }}>
          <Pill tone="paper" size={24}>
            {scene.note}
          </Pill>
        </div>
      ) : null}
    </div>
  );
};

/* ------------------------------------------------------------------ barChart */

type BarChart = Extract<Scene, { layout: "barChart" }>;
export const BarChartScene: React.FC<{ scene: BarChart }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const shot = useShot();
  const max = Math.max(...scene.bars.map((b) => b.value), 1e-9);
  const top = scene.bars.reduce((best, b, i) => (b.value > scene.bars[best].value ? i : best), 0);
  const n = scene.bars.length;
  return (
    <Card delay={2} style={{ padding: "40px 46px", display: "flex", flexDirection: "column", gap: 26 }}>
      {scene.title ? (
        <BodyText size={38} weight={800} style={{ letterSpacing: "-0.01em" }}>
          {scene.title}
        </BodyText>
      ) : null}
      {scene.bars.map((bar, i) => {
        const at = beatFrame(i, n, shot.shotFrames);
        const p = since(frame, at, 26);
        const text = bar.display ?? `${bar.value}${scene.unit ? ` ${scene.unit}` : ""}`;
        return (
          <div key={i} style={{ display: "flex", flexDirection: "column", gap: 8, opacity: clamp01(p * 4) }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
              <BodyText size={28} weight={700}>
                {bar.label}
              </BodyText>
              <div style={{ fontFamily: `${FONT_MONO}, monospace`, fontWeight: 500, fontSize: 30, color: i === top ? C.coral : C.navy }}>
                {countValue(text, p)}
              </div>
            </div>
            <div style={{ height: 44, borderRadius: 14, border: `${stroke}px solid ${C.navy}`, background: C.cream, overflow: "hidden" }}>
              <div
                style={{
                  height: "100%",
                  width: `${(bar.value / max) * 100 * (1 - (1 - p) ** 3)}%`,
                  background: i === top ? C.coral : C.blue,
                  borderRight: p > 0.02 ? `${stroke}px solid ${C.navy}` : "none",
                }}
              />
            </div>
          </div>
        );
      })}
      {scene.note ? <MonoLabel size={22}>{scene.note}</MonoLabel> : null}
    </Card>
  );
};

/* ------------------------------------------------------------------ checklist */

type Checklist = Extract<Scene, { layout: "checklist" }>;
const TICK_LENGTH = 40;
export const ChecklistScene: React.FC<{ scene: Checklist }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const shot = useShot();
  const n = scene.items.length;
  return (
    <Card delay={2} style={{ padding: "40px 46px", display: "flex", flexDirection: "column", gap: 22 }}>
      {scene.title ? (
        <BodyText size={38} weight={800} style={{ letterSpacing: "-0.01em" }}>
          {scene.title}
        </BodyText>
      ) : null}
      {scene.items.map((item, i) => {
        const at = beatFrame(i, n, shot.shotFrames);
        const slide = ENTER.slideLeft(since(frame, at));
        const tick = since(frame, at + 10, 12);
        return (
          <div key={i} style={{ display: "flex", alignItems: "center", gap: 26, padding: "14px 0", ...mergeLooks(slide) }}>
            <svg width="72" height="72" viewBox="0 0 72 72" style={{ flex: "none" }}>
              <rect x="4" y="4" width="64" height="64" rx="16" fill={item.done ? C.teal : C.paper} stroke={C.navy} strokeWidth={stroke + 1} />
              {item.done ? (
                <path
                  d="M18 37 L31 50 L55 22"
                  fill="none"
                  stroke={C.paper}
                  strokeWidth="8"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeDasharray={TICK_LENGTH + 20}
                  strokeDashoffset={drawOffset(TICK_LENGTH + 20, tick)}
                />
              ) : null}
            </svg>
            <BodyText size={34} weight={700} style={{ opacity: item.done ? 1 : 0.55 }}>
              {item.text}
            </BodyText>
          </div>
        );
      })}
    </Card>
  );
};

/* ------------------------------------------------------------------ chatBubbles */

type ChatBubbles = Extract<Scene, { layout: "chatBubbles" }>;
export const ChatBubblesScene: React.FC<{ scene: ChatBubbles }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const shot = useShot();
  const n = scene.messages.length;
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 26, padding: "10px 0" }}>
      {scene.messages.map((message, i) => {
        const at = beatFrame(i, n, shot.shotFrames);
        const p = since(frame, at, 12);
        const user = message.who === "user";
        const text = !user ? typedText(message.text, since(frame, at + 6, 30)) : message.text;
        return (
          <div key={i} style={{ display: "flex", justifyContent: user ? "flex-end" : "flex-start", ...mergeLooks(ENTER.pop(p)), transformOrigin: user ? "right bottom" : "left bottom" }}>
            <div
              style={{
                maxWidth: 740,
                padding: "24px 32px",
                borderRadius: radius,
                border: `${stroke}px solid ${C.navy}`,
                boxShadow: shadow,
                background: user ? C.navy : C.paper,
                color: user ? C.paper : C.navy,
                fontFamily: `${FONT_BODY}, sans-serif`,
                fontWeight: 700,
                fontSize: 34,
                lineHeight: 1.25,
                minHeight: 40,
              }}
            >
              {text || " "}
            </div>
          </div>
        );
      })}
    </div>
  );
};

/* ------------------------------------------------------------------ processFlow */

type ProcessFlow = Extract<Scene, { layout: "processFlow" }>;
export const ProcessFlowScene: React.FC<{ scene: ProcessFlow }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const shot = useShot();
  const n = scene.steps.length;
  const slot = CONTENT_WIDTH / n;
  const node = Math.min(150, slot - 36);
  const travel = since(frame, 8, Math.max(30, shot.shotFrames * 0.75)); // the dot runs along the whole line
  const reached = travel * (n - 1);
  const lineY = node / 2;
  return (
    <Card delay={2} style={{ padding: "44px 0 44px", display: "flex", flexDirection: "column", gap: 34 }}>
      {scene.title ? (
        <BodyText size={38} weight={800} style={{ padding: "0 46px", letterSpacing: "-0.01em" }}>
          {scene.title}
        </BodyText>
      ) : null}
      <div style={{ position: "relative", height: node + 90 }}>
        <svg width={CONTENT_WIDTH} height={node} style={{ position: "absolute", left: 0, top: 0 }}>
          <line x1={slot / 2} y1={lineY} x2={CONTENT_WIDTH - slot / 2} y2={lineY} stroke={C.navy} strokeWidth="6" strokeDasharray="4 12" strokeLinecap="round" />
          <line x1={slot / 2} y1={lineY} x2={slot / 2 + (CONTENT_WIDTH - slot) * travel} y2={lineY} stroke={C.coral} strokeWidth="8" strokeLinecap="round" />
          <circle cx={slot / 2 + (CONTENT_WIDTH - slot) * travel} cy={lineY} r="14" fill={C.coral} stroke={C.navy} strokeWidth="4" />
        </svg>
        {scene.steps.map((step, i) => {
          const lit = clamp01(reached - i + 0.5);
          const pop = ENTER.pop(since(frame, beatFrame(i, n, shot.shotFrames) - 4, 12));
          return (
            <div key={i} style={{ position: "absolute", left: i * slot, top: 0, width: slot, display: "flex", flexDirection: "column", alignItems: "center", gap: 14, ...mergeLooks(pop) }}>
              <div
                style={{
                  width: node,
                  height: node,
                  borderRadius: node,
                  border: `${stroke}px solid ${C.navy}`,
                  background: lit > 0.5 ? C.yellow : C.paper,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  boxShadow: lit > 0.5 ? shadow : "none",
                  transform: `scale(${1 + 0.08 * Math.sin(lit * Math.PI)})`,
                }}
              >
                {step.icon ? (
                  <Illustration name={step.icon} size={node * 0.72} />
                ) : (
                  <div style={{ fontFamily: `${FONT_BODY}, sans-serif`, fontWeight: 800, fontSize: node * 0.45, color: C.navy }}>{i + 1}</div>
                )}
              </div>
              <BodyText size={26} weight={700} style={{ textAlign: "center", maxWidth: slot - 8 }}>
                {step.label}
              </BodyText>
            </div>
          );
        })}
      </div>
    </Card>
  );
};

/* ------------------------------------------------------------------ canvas */

type Canvas = Extract<Scene, { layout: "canvas" }>;
type CanvasElement = Canvas["elements"][number];
const CELL_W = CONTENT_WIDTH / 12;
const CELL_H = CONTENT_HEIGHT / 12;
const GAP = 6;
const STROKE_LENGTH = 1000;

const CanvasItem: React.FC<{ element: CanvasElement; index: number }> = ({ element, index }) => {
  const frame = useCurrentFrame();
  const shot = useShot();
  const at = element.atPhrase ? shot.phraseFrame(element.atPhrase) : 6 + index * 8;
  const enter: EnterName = element.enter ?? shot.defaultEnter ?? "fade";
  const p = since(frame, at);
  const width = element.w * CELL_W - GAP * 2;
  const height = element.h * CELL_H - GAP * 2;
  const color = TONE[element.tone ?? "navy"] ?? C.navy;

  const emphasis: Look | null = element.emphasis ? EMPHASIS[element.emphasis](since(frame, at + MOTION.enterFrames, EMPHASIS_FRAMES), C.coral) : null;
  const loop: Look | null = element.loop && frame > at ? LOOP[element.loop](frame - at) : null;
  const wrapper = mergeLooks(ENTER[enter](p), emphasis, loop);
  const drawn = enter === "draw" ? p : 1;

  let body: React.ReactNode = null;
  if (element.kind === "text") {
    const text = element.text ?? "";
    const size = Math.max(22, Math.min(height * 0.62, (width / Math.max(4, text.length)) * 1.75, 120));
    body = (
      <div style={{ fontFamily: `${FONT_BODY}, sans-serif`, fontWeight: 800, fontSize: size, lineHeight: 1.08, color, textAlign: "center", letterSpacing: "-0.02em", overflowWrap: "anywhere" }}>
        {enter === "typewriter" ? typedText(text, p) || " " : text}
      </div>
    );
  } else if (element.kind === "number") {
    const value = element.text ?? "";
    const size = Math.max(28, Math.min(height * 0.7, (width / Math.max(2, value.length)) * 1.5, 150));
    body = (
      <div style={{ display: "flex", alignItems: "baseline", justifyContent: "center", gap: 10 }}>
        <span style={{ fontFamily: `${FONT_BODY}, sans-serif`, fontWeight: 800, fontSize: size, lineHeight: 1, color, letterSpacing: "-0.03em" }}>
          {enter === "countUp" ? countValue(value, p) : value}
        </span>
        {element.unit ? <span style={{ fontFamily: `${FONT_MONO}, monospace`, fontWeight: 500, fontSize: Math.max(20, size * 0.26), color: C.navy }}>{element.unit}</span> : null}
      </div>
    );
  } else if (element.kind === "icon") {
    body = <Illustration name={element.icon ?? "spark"} size={Math.min(width, height)} />;
  } else if (element.kind === "shape") {
    const r = element.shape === "circle" ? "50%" : element.shape === "pill" ? 999 : 22;
    body = (
      <svg width={width} height={height} style={{ overflow: "visible" }}>
        <rect
          x={stroke}
          y={stroke}
          width={width - stroke * 2}
          height={height - stroke * 2}
          rx={typeof r === "number" ? Math.min(r, height / 2) : Math.min(width, height) / 2}
          fill={color}
          fillOpacity={clamp01(drawn * 1.4 - 0.4)}
          stroke={C.navy}
          strokeWidth={stroke}
          pathLength={STROKE_LENGTH}
          strokeDasharray={STROKE_LENGTH}
          strokeDashoffset={drawOffset(STROKE_LENGTH, drawn)}
        />
      </svg>
    );
    if (element.text) {
      body = (
        <div style={{ position: "relative", width, height }}>
          {body}
          <div style={{ position: "absolute", inset: 0, display: "flex", alignItems: "center", justifyContent: "center", padding: 14, textAlign: "center", fontFamily: `${FONT_BODY}, sans-serif`, fontWeight: 800, fontSize: Math.max(22, Math.min(height * 0.36, 54)), color: color === C.navy ? C.paper : C.navy, lineHeight: 1.1 }}>
            {element.text}
          </div>
        </div>
      );
    }
  } else {
    const dir = element.direction ?? "right";
    const horizontal = dir === "left" || dir === "right";
    const head = element.kind === "arrow";
    const w = horizontal ? width : height;
    const h = 40;
    const flip = dir === "left" || dir === "up" ? -1 : 1;
    body = (
      <svg width={width} height={height} style={{ overflow: "visible" }}>
        <g transform={`translate(${width / 2} ${height / 2}) rotate(${horizontal ? 0 : 90}) scale(${flip} 1) translate(${-w / 2} ${-h / 2})`}>
          <path d={`M4 ${h / 2} H${w - 6}`} stroke={color} strokeWidth="10" strokeLinecap="round" fill="none" pathLength={STROKE_LENGTH} strokeDasharray={STROKE_LENGTH} strokeDashoffset={drawOffset(STROKE_LENGTH, drawn)} />
          {head ? (
            <path d={`M${w - 30} 4 L${w - 4} ${h / 2} L${w - 30} ${h - 4}`} stroke={color} strokeWidth="10" strokeLinecap="round" strokeLinejoin="round" fill="none" opacity={clamp01((drawn - 0.7) * 4)} />
          ) : null}
        </g>
      </svg>
    );
  }

  const underline = element.emphasis === "underline" ? (EMPHASIS.underline(since(frame, at + MOTION.enterFrames, EMPHASIS_FRAMES), C.coral).underline ?? 0) : 0;
  const circle = element.emphasis === "circle" ? (EMPHASIS.circle(since(frame, at + MOTION.enterFrames, EMPHASIS_FRAMES), C.coral).circle ?? 0) : 0;

  return (
    <div
      style={{
        position: "absolute",
        left: element.x * CELL_W + GAP,
        top: element.y * CELL_H + GAP,
        width,
        height,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        ...wrapper,
      }}
    >
      {body}
      {underline > 0 ? <div style={{ position: "absolute", left: "8%", bottom: 2, height: 10, borderRadius: 6, background: C.coral, width: `${underline * 84}%` }} /> : null}
      {circle > 0 ? (
        <svg width={width + 24} height={height + 24} style={{ position: "absolute", left: -12, top: -12, overflow: "visible" }}>
          <ellipse cx={(width + 24) / 2} cy={(height + 24) / 2} rx={(width + 24) / 2 - 4} ry={(height + 24) / 2 - 4} fill="none" stroke={C.coral} strokeWidth="7" pathLength={STROKE_LENGTH} strokeDasharray={STROKE_LENGTH} strokeDashoffset={drawOffset(STROKE_LENGTH, circle)} />
        </svg>
      ) : null}
    </div>
  );
};

export const CanvasScene: React.FC<{ scene: Canvas }> = ({ scene }) => (
  <div style={{ position: "relative", width: CONTENT_WIDTH, height: CONTENT_HEIGHT }}>
    {scene.elements.map((element, i) => (
      <CanvasItem key={i} element={element} index={i} />
    ))}
  </div>
);
