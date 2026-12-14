import { z } from "zod";
import format from "../../content/render/v1.json";

/* ------------------------------------------------------------------ */
/* Illustrations                                                       */
/* ------------------------------------------------------------------ */

export const ILLUSTRATION_NAMES = [
  "person",
  "person-thinking",
  "robot-arm",
  "car",
  "gamepad",
  "phone",
  "globe",
  "chip",
  "lock",
  "chat",
  "comment",
  "cloud",
  "clock",
  "mountain",
  "sun",
  "tree",
  "ball-fall",
  "database",
  "document",
  "play",
  "spark",
  "world-grid",
  "cube",
  "graph",
  "check",
  "cross",
] as const;

export type IllustrationName = (typeof ILLUSTRATION_NAMES)[number];
export const illustrationSchema = z.enum(ILLUSTRATION_NAMES);

/* ------------------------------------------------------------------ */
/* Plans (Agent 01)                                                    */
/* ------------------------------------------------------------------ */

export const PLATFORMS = ["tiktok", "reels", "shorts"] as const;
export type Platform = (typeof PLATFORMS)[number];
export const platformSchema = z.enum(PLATFORMS);

export const PLATFORM_LABEL: Record<Platform, string> = {
  tiktok: "TikTok",
  reels: "Instagram Reels",
  shorts: "YouTube Shorts",
};

/**
 * Structural schema only. Display limits (angle ≤100, source ≤64…) are applied
 * by `normalizePlanVariant`, so a model writing 106 chars for a display-only
 * field can never discard an otherwise valid plan.
 */
export const chapterOutlineSchema = z.object({
  label: z.string().trim().min(2).max(40),
  narration: z.string().trim().min(40).max(900),
  visualIdea: z.string().trim().min(3).max(400),
  source: z.string().trim().max(200).optional(),
});

export const planVariantSchema = z.object({
  platform: platformSchema,
  angle: z.string().trim().min(4).max(160),
  title: z.string().trim().min(3).max(160),
  hook: z.string().trim().min(3).max(180),
  caption: z.string().trim().min(10).max(1000),
  hashtags: z.array(z.string().trim().min(2).max(40)).min(1).max(10),
  whyItWorks: z.string().trim().min(10).max(600),
  estDurationSec: z.number().int().min(1).max(600),
  outline: z.array(chapterOutlineSchema).min(4).max(12),
});

export const planBundleSchema = z.object({
  variants: z.array(planVariantSchema).min(1).max(3),
});

export type ChapterOutline = z.infer<typeof chapterOutlineSchema>;
export type PlanVariant = z.infer<typeof planVariantSchema>;
export type PlanBundle = z.infer<typeof planBundleSchema>;

/* ------------------------------------------------------------------ */
/* Scenes (Agent 02) — fixed layout catalogue                          */
/* ------------------------------------------------------------------ */

const short = (max: number, min = 1) => z.string().trim().min(min).max(max);

export const SCENE_LAYOUTS = [
  "hookAnalogy",
  "definitionCard",
  "flowDiagram",
  "promptWorld",
  "statHero",
  "countGrid",
  "capabilityMeter",
  "timeline",
  "comparisonSplit",
  "quizCards",
  "ctaCard",
  "bulletIcons",
  "heroCard",
] as const;
export type SceneLayoutName = (typeof SCENE_LAYOUTS)[number];

export const sceneSchemas = [
  z.object({
    layout: z.literal("hookAnalogy"),
    badge: short(24).optional(),
    payoff: short(24),
    illustration: illustrationSchema,
    sideNote: short(46).optional(),
    supportingText: short(60).optional(),
  }),
  z.object({
    layout: z.literal("definitionCard"),
    icon: illustrationSchema,
    term: short(30),
    subtitle: short(76),
    chips: z.array(short(18)).max(3).optional(),
  }),
  z.object({
    layout: z.literal("flowDiagram"),
    badge: short(24).optional(),
    leftLabel: short(26),
    rightLabel: short(26),
    leftIllustration: illustrationSchema,
    rightIllustration: illustrationSchema,
    arrowLabel: short(18).optional(),
  }),
  z.object({
    layout: z.literal("promptWorld"),
    badge: short(24).optional(),
    prompt: short(64),
    illustration: illustrationSchema,
    note: short(48).optional(),
  }),
  z.object({
    layout: z.literal("statHero"),
    value: short(10),
    unit: short(20),
    label: short(64),
    note: short(64).optional(),
  }),
  z.object({
    layout: z.literal("countGrid"),
    value: short(10),
    label: short(52),
    total: z.number().int().min(20).max(200),
    filled: z.number().int().min(1).max(200),
  }),
  z.object({
    layout: z.literal("capabilityMeter"),
    value: short(10),
    unit: short(18),
    label: short(52),
    percent: z.number().min(0).max(100),
    note: short(64).optional(),
  }),
  z.object({
    layout: z.literal("timeline"),
    items: z
      .array(
        z.object({
          year: short(10),
          label: short(44),
        }),
      )
      .min(2)
      .max(4),
  }),
  z.object({
    layout: z.literal("comparisonSplit"),
    leftTitle: short(26),
    rightTitle: short(26),
    leftItems: z.array(short(34, 2)).min(1).max(2),
    rightItems: z.array(short(34, 2)).min(1).max(2),
    leftTone: z.enum(["good", "bad"]),
  }),
  z.object({
    layout: z.literal("quizCards"),
    question: short(54),
    options: z
      .array(
        z.object({
          label: short(18),
          illustration: illustrationSchema,
          highlight: z.boolean(),
        }),
      )
      .min(2)
      .max(3),
  }),
  z.object({
    layout: z.literal("ctaCard"),
    title: short(30),
    action: short(30),
    subtitle: short(48),
    illustration: illustrationSchema,
  }),
  z.object({
    layout: z.literal("bulletIcons"),
    title: short(44).optional(),
    items: z
      .array(
        z.object({
          icon: illustrationSchema,
          title: short(28),
          text: short(44).optional(),
        }),
      )
      .min(2)
      .max(3),
  }),
  z.object({
    layout: z.literal("heroCard"),
    badge: short(24).optional(),
    title: short(44),
    subtitle: short(78),
    illustration: illustrationSchema,
    footnote: short(50).optional(),
  }),
] as const;

export const sceneSchema = z.discriminatedUnion("layout", sceneSchemas);
export type Scene = z.infer<typeof sceneSchema>;
export type SceneLayout = Scene["layout"];

export const chapterSpecSchema = z.object({
  label: z.string().trim().min(2).max(40),
  narration: z.string().trim().min(40).max(900),
  caption: z.string().trim().min(10).max(900),
  highlights: z.array(z.string().trim().min(2).max(60)).min(1).max(3),
  source: z.string().trim().max(120).optional(),
  scene: sceneSchema,
});

export const videoSpecSchema = z.object({
  title: z.string().trim().min(3).max(120),
  chapters: z.array(chapterSpecSchema).min(4).max(12),
});

export const agent02OutputSchema = z.object({
  chapters: z
    .array(
      z.object({
        highlights: z
          .array(z.string().trim().min(2).max(60))
          .min(1)
          .max(3),
        source: z.string().trim().max(120).optional(),
        scene: sceneSchema,
      }),
    )
    .min(4)
    .max(12),
});

export type Agent02Output = z.infer<typeof agent02OutputSchema>;
export type ChapterSpec = z.infer<typeof chapterSpecSchema>;
export type VideoSpec = z.infer<typeof videoSpecSchema>;

/* ------------------------------------------------------------------ */
/* Render-time props                                                   */
/* ------------------------------------------------------------------ */

export type WordTiming = {
  text: string;
  /** seconds, relative to the start of the chapter audio */
  start: number;
  end: number;
  /** index of the first character inside the caption */
  charStart: number;
  highlight: boolean;
};

export type RenderChapter = {
  label: string;
  narration: string;
  caption: string;
  highlights: string[];
  source?: string;
  scene: Scene;
  audioSrc: string;
  audioDurationSec: number;
  startFrame: number;
  durationInFrames: number;
  leadFrames: number;
  words: WordTiming[];
};

export type RenderFormat = {
  palette: Record<string, string>;
  brand: { wordmark: string; sourcePrefix: string };
};

export type ExplainerProps = {
  title: string;
  brand: string;
  chapters: RenderChapter[];
  bgmSrc?: string | null;
  bgmVolume: number;
  /** Absolute base URL of the local media server (audio + fonts). */
  mediaBase: string;
  /** Pinned format tokens for this render (palette + brand). */
  format?: RenderFormat;
};

export const defaultExplainerProps: ExplainerProps = {
  title: "Demo",
  brand: format.brand.wordmark,
  chapters: [],
  bgmSrc: null,
  bgmVolume: 0.09,
  mediaBase: "",
  format: { palette: format.palette, brand: format.brand },
};

/** Illustrations selectable by the planner (no UI-only glyphs). */
export const PROMPT_ILLUSTRATIONS = ILLUSTRATION_NAMES.filter(
  (n) => n !== "check" && n !== "cross",
);
