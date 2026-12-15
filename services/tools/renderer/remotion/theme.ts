import format from "../config/render-v1.json";
import motion from "../../../../packages/contracts/generated/motion.json";

export const F = format;

/**
 * Palette tokens become CSS variables with the current palette as fallback.
 * The composition root injects the pinned profile's palette, so a versioned
 * format can change colors without rewriting every illustration component.
 */
export const C = Object.fromEntries(
  Object.entries(format.palette).map(([key, value]) => [
    key,
    `var(--st-${key}, ${value})`,
  ]),
) as Record<keyof typeof format.palette, string>;
export const LAYOUT = format.layout;
export const TYPE = format.typography;
export const CANVAS = format.canvas;
/** Timing of the motion engine; generated from the contracts so the director's checks predict the same beats. */
export const MOTION = motion;

export const FONT_BODY = "Be Vietnam Pro";
export const FONT_MONO = "IBM Plex Mono";
export const FONT_WORDMARK = "Poppins";

export const FONT_FILES: Array<{ family: string; weight: string; file: string }> = [
  { family: FONT_BODY, weight: "400", file: "BeVietnamPro-Regular.ttf" },
  { family: FONT_BODY, weight: "600", file: "BeVietnamPro-SemiBold.ttf" },
  { family: FONT_BODY, weight: "700", file: "BeVietnamPro-Bold.ttf" },
  { family: FONT_BODY, weight: "800", file: "BeVietnamPro-ExtraBold.ttf" },
  { family: FONT_MONO, weight: "400", file: "IBMPlexMono-Regular.ttf" },
  { family: FONT_MONO, weight: "500", file: "IBMPlexMono-Medium.ttf" },
  { family: FONT_WORDMARK, weight: "600", file: "Poppins-SemiBold.ttf" },
];

export const stroke = 3;
export const radius = 26;

export const shadow = `8px 8px 0 0 ${C.navy}`;
