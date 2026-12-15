/**
 * The motion library: every named effect of the vocabulary in `contracts/marketing/motion.py`.
 *
 * Pure functions of progress (0..1) or frame, so they are unit-tested without a browser. The records are
 * typed by the generated contract types: adding a name to the vocabulary and forgetting to implement it
 * here is a compile error, and `tests/motion.test.ts` checks that every effect is well-behaved.
 */
import type React from "react";
import type { RenderShot } from "../../../../packages/contracts/generated/types";
import type { Scene } from "./types";

type CanvasScene = Extract<Scene, { layout: "canvas" }>;
type CanvasElement = CanvasScene["elements"][number];

export type EnterName = NonNullable<RenderShot["enter"]>;
export type CameraName = NonNullable<RenderShot["camera"]>;
export type TransitionName = NonNullable<RenderShot["transition"]>;
export type EmphasisName = NonNullable<CanvasElement["emphasis"]>;
export type LoopName = NonNullable<CanvasElement["loop"]>;
export type SceneCueName = NonNullable<RenderShot["cues"]>[number]["effect"];

/** What an effect does to an element, as CSS. `underline`/`circle` are 0..1 stroke fractions to draw. */
export type Look = {
  opacity?: number;
  transform?: string;
  filter?: string;
  clipPath?: string;
  underline?: number;
  circle?: number;
};

export const clamp01 = (p: number): number => Math.max(0, Math.min(1, p));
const easeOut = (p: number): number => 1 - (1 - clamp01(p)) ** 3;
const easeOutBack = (p: number): number => {
  const t = clamp01(p) - 1;
  return 1 + 2.2 * t ** 3 + 1.2 * t ** 2;
};

/* ------------------------------------------------------------------ */
/* enter: progress 0 (hidden) → 1 (settled)                            */
/* ------------------------------------------------------------------ */

export const ENTER: Record<EnterName, (p: number) => Look> = {
  fade: (p) => ({ opacity: clamp01(p) }),
  pop: (p) => ({ opacity: clamp01(p * 3), transform: `scale(${0.4 + 0.6 * easeOutBack(p)})` }),
  slideUp: (p) => ({ opacity: clamp01(p * 2.5), transform: `translateY(${(1 - easeOut(p)) * 70}px)` }),
  slideDown: (p) => ({ opacity: clamp01(p * 2.5), transform: `translateY(${-(1 - easeOut(p)) * 70}px)` }),
  slideLeft: (p) => ({ opacity: clamp01(p * 2.5), transform: `translateX(${(1 - easeOut(p)) * 110}px)` }),
  slideRight: (p) => ({ opacity: clamp01(p * 2.5), transform: `translateX(${-(1 - easeOut(p)) * 110}px)` }),
  scale: (p) => ({ opacity: clamp01(p * 2), transform: `scale(${0.85 + 0.15 * easeOut(p)})` }),
  wipe: (p) => ({ clipPath: `inset(0 ${((1 - easeOut(p)) * 100).toFixed(2)}% 0 0)` }),
  blur: (p) => ({ opacity: clamp01(p * 2), filter: `blur(${((1 - easeOut(p)) * 16).toFixed(2)}px)` }),
  // text and numbers are revealed by `typedText` / `countValue`; any other element just fades in
  typewriter: (p) => ({ opacity: clamp01(p * 6) }),
  countUp: (p) => ({ opacity: clamp01(p * 6) }),
  // strokes are drawn with `drawOffset`; the fill of a drawn shape fades in behind it
  draw: (p) => ({ opacity: clamp01(p * 3) }),
};

/** The first ``p`` of the characters of ``text`` (a typewriter). */
export function typedText(text: string, p: number): string {
  return text.slice(0, Math.round(text.length * clamp01(p)));
}

/** A number that counts up to its target, keeping decimals, grouping and any prefix/suffix. */
export function countValue(text: string, p: number): string {
  const match = /\d[\d.,]*/.exec(text);
  if (!match) return text;
  const raw = match[0];
  const normal = raw.replace(/,(?=\d{3}\b)/g, "").replace(",", ".");
  const target = Number(normal);
  if (!Number.isFinite(target)) return text;
  const decimals = normal.includes(".") ? normal.split(".")[1].length : 0;
  const shown = (target * easeOut(p)).toFixed(decimals);
  const out = raw.includes(",") && decimals === 0 ? Number(shown).toLocaleString("en-US") : shown.replace(".", raw.includes(",") && decimals ? "," : ".");
  return text.slice(0, match.index) + out + text.slice(match.index + raw.length);
}

/** `stroke-dashoffset` for a path of ``length`` that is drawn as ``p`` goes 0 → 1. */
export function drawOffset(length: number, p: number): number {
  return length * (1 - easeOut(p));
}

/* ------------------------------------------------------------------ */
/* emphasis: t 0 (just fired) → 1 (over)                               */
/* ------------------------------------------------------------------ */

export const EMPHASIS_FRAMES = 18;

export const EMPHASIS: Record<EmphasisName, (t: number, accent: string) => Look> = {
  pulse: (t) => ({ transform: `scale(${1 + 0.07 * Math.sin(clamp01(t) * Math.PI * 4) * (1 - clamp01(t))})` }),
  shake: (t) => ({ transform: `translateX(${Math.sin(clamp01(t) * Math.PI * 10) * 12 * (1 - clamp01(t))}px)` }),
  glow: (t, accent) => ({ filter: `drop-shadow(0 0 ${(30 * Math.sin(clamp01(t) * Math.PI)).toFixed(1)}px ${accent})` }),
  underline: (t) => ({ underline: easeOut(t) }),
  circle: (t) => ({ circle: easeOut(t) }),
  punch: (t) => ({ transform: `scale(${1 + 0.12 * Math.sin(clamp01(t) * Math.PI)})` }),
  flash: (t) => ({ filter: `brightness(${(1 + 0.3 * (1 - clamp01(t))).toFixed(3)})` }),
};

/* ------------------------------------------------------------------ */
/* camera: progress through the shot 0 → 1                             */
/* ------------------------------------------------------------------ */

export const CAMERA: Record<CameraName, (p: number) => Look> = {
  none: () => ({}),
  push: (p) => ({ transform: `scale(${1 + 0.06 * clamp01(p)})` }),
  pull: (p) => ({ transform: `scale(${1.06 - 0.06 * clamp01(p)})` }),
  panLeft: (p) => ({ transform: `translateX(${-28 * clamp01(p)}px) scale(1.04)` }),
  panRight: (p) => ({ transform: `translateX(${28 * clamp01(p)}px) scale(1.04)` }),
  drift: (p) => ({
    transform: `translate(${(Math.sin(clamp01(p) * Math.PI) * 14).toFixed(2)}px, ${(Math.cos(clamp01(p) * Math.PI) * 10).toFixed(2)}px) scale(1.03)`,
  }),
};

/* ------------------------------------------------------------------ */
/* transition between two shots: p 0 → 1 over the overlap              */
/* ------------------------------------------------------------------ */

export type TransitionLooks = { in: Look; out: Look };

/** A polygon that reveals the box like the hand of a clock, from 12 o'clock, ``p`` of the way round. */
export function clockPolygon(p: number): string {
  const angle = clamp01(p) * 360;
  const pts: string[] = ["50% 50%", "50% 0%"];
  const corners: Array<[number, string]> = [[45, "100% 0%"], [135, "100% 100%"], [225, "0% 100%"], [315, "0% 0%"]];
  for (const [a, point] of corners) if (angle > a) pts.push(point);
  const rad = (angle * Math.PI) / 180;
  const dx = Math.sin(rad);
  const dy = -Math.cos(rad);
  const scale = 50 / Math.max(Math.abs(dx), Math.abs(dy), 1e-6);
  pts.push(`${(50 + dx * scale).toFixed(2)}% ${(50 + dy * scale).toFixed(2)}%`);
  return `polygon(${pts.join(", ")})`;
}

export const TRANSITION: Record<TransitionName, (p: number) => TransitionLooks> = {
  cut: () => ({ in: {}, out: { opacity: 0 } }),
  fade: (p) => ({ in: { opacity: easeOut(p) }, out: { opacity: 1 - clamp01(p) } }),
  slide: (p) => ({
    in: { transform: `translateX(${(1 - easeOut(p)) * 100}%)` },
    out: { transform: `translateX(${-easeOut(p) * 30}%)`, opacity: 1 - clamp01(p) },
  }),
  wipe: (p) => ({ in: { clipPath: `inset(0 ${((1 - easeOut(p)) * 100).toFixed(2)}% 0 0)` }, out: {} }),
  flip: (p) => ({
    in: { transform: `perspective(1200px) rotateY(${(1 - easeOut(p)) * 90}deg)`, opacity: p > 0.5 ? 1 : 0 },
    out: { transform: `perspective(1200px) rotateY(${-easeOut(p) * 90}deg)`, opacity: p < 0.5 ? 1 : 0 },
  }),
  clock: (p) => ({ in: { clipPath: clockPolygon(p) }, out: {} }),
  zoom: (p) => ({
    in: { opacity: easeOut(p), transform: `scale(${0.6 + 0.4 * easeOut(p)})` },
    out: { opacity: 1 - clamp01(p), transform: `scale(${1 + 0.2 * clamp01(p)})` },
  }),
};

/* ------------------------------------------------------------------ */
/* loop: an element that keeps moving                                  */
/* ------------------------------------------------------------------ */

export const LOOP: Record<LoopName, (frame: number) => Look> = {
  float: (f) => ({ transform: `translateY(${(Math.sin(f / 18) * 10).toFixed(2)}px)` }),
  spin: (f) => ({ transform: `rotate(${(f * 2) % 360}deg)` }),
  pulse: (f) => ({ transform: `scale(${(1 + 0.05 * Math.sin(f / 6)).toFixed(4)})` }),
  wiggle: (f) => ({ transform: `rotate(${(Math.sin(f / 4) * 4).toFixed(2)}deg)` }),
  blink: (f) => ({ opacity: 0.55 + 0.45 * (0.5 + 0.5 * Math.sin(f / 6)) }),
};

/* ------------------------------------------------------------------ */

/** Several looks at once: transforms and filters stack, opacities multiply, a clip-path wins last. */
export function mergeLooks(...looks: Array<Look | null | undefined>): React.CSSProperties {
  const out: React.CSSProperties = {};
  const transforms: string[] = [];
  const filters: string[] = [];
  let opacity = 1;
  let touched = false;
  for (const look of looks) {
    if (!look) continue;
    if (look.transform) transforms.push(look.transform);
    if (look.filter) filters.push(look.filter);
    if (look.opacity !== undefined) {
      opacity *= look.opacity;
      touched = true;
    }
    if (look.clipPath) out.clipPath = look.clipPath;
  }
  if (transforms.length) out.transform = transforms.join(" ");
  if (filters.length) out.filter = filters.join(" ");
  if (touched) out.opacity = opacity;
  return out;
}

/** Frames per second of the composition, used by helpers that think in seconds. */
export const FPS = 30;

/** Every vocabulary name this module implements, as `family:name` (matches `effect_ids()` in Python). */
export function implementedEffects(): string[] {
  const family = (key: string, names: string[]) => names.map((n) => `${key}:${n}`);
  return [
    ...family("enter", Object.keys(ENTER)),
    ...family("emphasis", Object.keys(EMPHASIS)),
    ...family("camera", Object.keys(CAMERA)),
    ...family("transition", Object.keys(TRANSITION)),
    ...family("loop", Object.keys(LOOP)),
  ];
}
