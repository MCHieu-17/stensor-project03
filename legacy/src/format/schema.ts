import { z } from "zod";
import { SCENE_LAYOUTS } from "../video/spec";

const color = z
  .string()
  .trim()
  .regex(
    /^(#[0-9a-f]{3}|#[0-9a-f]{6}|rgba?\([\d\s.,%]+\))$/i,
    "Màu phải là hex (#RRGGBB) hoặc rgba().",
  );

export const paletteSchema = z
  .object({
    cream: color,
    paper: color,
    navy: color,
    coral: color,
    yellow: color,
    blue: color,
    sky: color,
    periwinkle: color,
    periwinkleSoft: color,
    teal: color,
    red: color,
    muted: color,
    gridLine: color,
    gridLineMajor: color,
  })
  .strict();

export type FormatPalette = z.infer<typeof paletteSchema>;

const layoutName = z.enum(SCENE_LAYOUTS);

export const layoutPolicySchema = z
  .object({
    allowed: z.array(layoutName).min(5).max(SCENE_LAYOUTS.length),
    first: z.array(layoutName).min(1),
    last: z.array(layoutName).min(1),
    maxRepeat: z.number().int().min(1).max(4),
    minDistinct: z.number().int().min(3).max(SCENE_LAYOUTS.length),
    noAdjacentRepeat: z.boolean(),
  })
  .strict();

export const formatLimitsSchema = z
  .object({
    chapters: z.number().int().min(4).max(12),
    narrationWordsMin: z.number().int().min(12).max(60),
    narrationWordsMax: z.number().int().min(16).max(70),
    narrationWordsTotalMin: z.number().int().min(40).max(840),
    narrationWordsTotalMax: z.number().int().min(40).max(840),
    lastChapterWordsMin: z.number().int().min(5).max(40),
    captionCharsMax: z.number().int().min(120).max(300),
    postCaptionWordsMax: z.number().int().min(15).max(80),
    postCaptionCharsMax: z.number().int().min(180).max(500),
    angleCharsMax: z.number().int().min(40).max(200),
    titleCharsMax: z.number().int().min(40).max(200),
    hookCharsMax: z.number().int().min(40).max(220),
    whyItWorksCharsMax: z.number().int().min(80).max(600),
    visualIdeaCharsMax: z.number().int().min(60).max(400),
    chapterLabelMax: z.number().int().min(8).max(40),
    sourceCharsMax: z.number().int().min(20).max(120),
    durationSecMin: z.number().int().min(30).max(240),
    durationSecMax: z.number().int().min(45).max(300),
  })
  .strict();

export const formatStructureSchema = z
  .object({
    key: z.string().trim().min(1).max(24),
    label: z.string().trim().min(2).max(24),
    goal: z.string().trim().min(8).max(240),
    preferredLayouts: z.array(layoutName).min(1),
  })
  .strict();

const formatProfileBaseSchema = z
  .object({
    schemaVersion: z.literal(1),
    id: z.string().regex(/^v\d+$/),
    status: z.enum(["draft", "active", "archived"]),
    label: z.string().trim().min(1).max(80),
    createdAt: z.string().min(10).max(40),
    publishedAt: z.string().min(10).max(40).optional(),
    basedOn: z.string().regex(/^v\d+$/).nullable(),
    renderSpecVersion: z.literal(1),
    instruction: z.string().max(4000),
    summary: z.string().trim().min(3).max(800),
    sampleHashes: z.array(z.string().regex(/^[a-f0-9]{64}$/)).max(50),
    brand: z
      .object({
        wordmark: z.string().trim().min(1).max(24),
        sourcePrefix: z.string().trim().max(24),
      })
      .strict(),
    palette: paletteSchema,
    timing: z
      .object({
        wordsPerSecond: z.number().min(1).max(5),
        targetWpm: z.number().int().min(60).max(260),
        leadSec: z.number().min(0).max(2),
        tailSec: z.number().min(0).max(3),
      })
      .strict(),
    limits: formatLimitsSchema,
    structure: z.array(formatStructureSchema).min(4).max(12),
    language: z
      .object({
        tone: z.string().trim().min(10).max(600),
        rules: z.array(z.string().trim().min(3).max(240)).max(20),
        banned: z.array(z.string().trim().min(1).max(120)).max(20),
        numbersAsWords: z.boolean(),
      })
      .strict(),
    visual: z
      .object({
        brief: z.string().trim().min(10).max(1200),
        layoutPolicy: layoutPolicySchema,
      })
      .strict(),
    sourcePolicy: z
      .object({
        maxCreditedChapters: z.number().int().min(0).max(5),
        creditFormat: z.string().trim().min(1).max(80),
      })
      .strict(),
    voiceStyle: z
      .object({
        pace: z.string().trim().max(80),
        delivery: z.string().trim().max(300),
        englishTerms: z.string().trim().max(200),
      })
      .strict(),
    metadata: z
      .object({
        changeNotes: z.array(z.string().trim().max(240)).max(12),
        warnings: z.array(z.string().trim().max(240)).max(12),
      })
      .strict(),
  })
  .strict();

export const formatProfileSchema = formatProfileBaseSchema.superRefine((profile, ctx) => {
    const l = profile.limits;
    const add = (path: (string | number)[], message: string) =>
      ctx.addIssue({ code: "custom", message, path });

    if (l.narrationWordsMin > l.narrationWordsMax) {
      add(["limits", "narrationWordsMin"], "Số từ tối thiểu không được lớn hơn tối đa.");
    }
    if (l.durationSecMin >= l.durationSecMax) {
      add(["limits", "durationSecMin"], "Thời lượng tối thiểu phải nhỏ hơn tối đa.");
    }
    if (l.narrationWordsTotalMin > l.narrationWordsTotalMax) {
      add(["limits", "narrationWordsTotalMin"], "Tổng từ tối thiểu không được lớn hơn tối đa.");
    }

    const floor = (l.chapters - 1) * l.narrationWordsMin + l.lastChapterWordsMin;
    const ceil = l.chapters * l.narrationWordsMax;
    if (l.narrationWordsTotalMin < floor) {
      add(
        ["limits", "narrationWordsTotalMin"],
        `Tổng từ tối thiểu phải ≥ ${floor} với ${l.chapters} chương hiện tại.`,
      );
    }
    if (l.narrationWordsTotalMax > ceil) {
      add(
        ["limits", "narrationWordsTotalMax"],
        `Tổng từ tối đa phải ≤ ${ceil} với ${l.chapters} chương hiện tại.`,
      );
    }
    if (l.captionCharsMax < Math.ceil(l.narrationWordsMax * 4.2)) {
      add(
        ["limits", "captionCharsMax"],
        `Giới hạn ký tự quá thấp cho ${l.narrationWordsMax} từ; cần ít nhất ${Math.ceil(
          l.narrationWordsMax * 4.2,
        )} ký tự.`,
      );
    }

    const maxSpeechSec = l.narrationWordsTotalMax / profile.timing.wordsPerSecond;
    const overhead = l.chapters * (profile.timing.leadSec + profile.timing.tailSec);
    if (l.durationSecMax < maxSpeechSec + overhead) {
      add(
        ["limits", "durationSecMax"],
        `Thời lượng tối đa không đủ cho ${l.narrationWordsTotalMax} từ (cần ít nhất ${Math.ceil(
          maxSpeechSec + overhead,
        )} giây).`,
      );
    }

    if (profile.structure.length !== l.chapters) {
      add(
        ["structure"],
        `Cấu trúc phải có đúng ${l.chapters} nhịp (hiện ${profile.structure.length}).`,
      );
    }
    if (profile.sourcePolicy.maxCreditedChapters > l.chapters) {
      add(["sourcePolicy", "maxCreditedChapters"], "Số chương có nguồn vượt số chương.");
    }

    const policy = profile.visual.layoutPolicy;
    if (policy.minDistinct > l.chapters) {
      add(["visual", "layoutPolicy", "minDistinct"], "Số layout tối thiểu vượt số chương.");
    }
    if (policy.first.some((name) => !policy.allowed.includes(name))) {
      add(["visual", "layoutPolicy", "first"], "Layout mở bài không nằm trong danh sách cho phép.");
    }
    if (policy.last.some((name) => !policy.allowed.includes(name))) {
      add(["visual", "layoutPolicy", "last"], "Layout kết bài không nằm trong danh sách cho phép.");
    }
    for (const beat of profile.structure) {
      if (beat.preferredLayouts.some((name) => !policy.allowed.includes(name))) {
        add(
          ["structure"],
          `Nhịp "${beat.label}" dùng layout không nằm trong danh sách cho phép.`,
        );
      }
    }

    const pairs: Array<[keyof FormatPalette, keyof FormatPalette]> = [
      ["navy", "cream"],
      ["navy", "paper"],
    ];
    for (const [fg, bg] of pairs) {
      const ratio = contrastRatio(profile.palette[fg], profile.palette[bg]);
      if (ratio !== null && ratio < 4.5) {
        add(
          ["palette", fg],
          `Tương phản ${fg}/${bg} chỉ ${ratio.toFixed(1)}:1, cần ít nhất 4.5:1.`,
        );
      }
    }
  });

export type FormatProfile = z.infer<typeof formatProfileSchema>;
export type FormatLimits = z.infer<typeof formatLimitsSchema>;

export const formatIndexSchema = z
  .object({
    schemaVersion: z.literal(1),
    active: z.string().regex(/^v\d+$/),
    versions: z
      .array(
        z
          .object({
            id: z.string().regex(/^v\d+$/),
            status: z.enum(["active", "archived"]),
            createdAt: z.string(),
            publishedAt: z.string().optional(),
            checksum: z.string().length(64),
            sampleHashes: z.array(z.string().regex(/^[a-f0-9]{64}$/)),
            summary: z.string().max(800),
          })
          .strict(),
      )
      .min(1),
  })
  .strict();

export type FormatIndex = z.infer<typeof formatIndexSchema>;

export const formatDraftSchema = z
  .object({
    schemaVersion: z.literal(1),
    id: z.string().min(4).max(40),
    status: z.enum(["queued", "running", "ready", "failed"]),
    instruction: z.string().trim().min(10).max(2000),
    baseVersion: z.string().regex(/^v\d+$/),
    sampleHashes: z.array(z.string().regex(/^[a-f0-9]{64}$/)),
    createdAt: z.string(),
    updatedAt: z.string(),
    error: z.string().max(2000).optional(),
    proposed: formatProfileSchema.optional(),
    rationale: z.string().max(3000).optional(),
    warnings: z.array(z.string().max(300)).max(12).default([]),
    changeNotes: z.array(z.string().max(300)).max(20).default([]),
  })
  .strict();

export type FormatDraft = z.infer<typeof formatDraftSchema>;

/** The format editor returns the editable sections; ids/metadata are server-owned. */
export const formatProposalSchema = z
  .object({
    summary: z.string().trim().min(3).max(800),
    rationale: z.string().trim().min(10).max(3000),
    changeNotes: z.array(z.string().trim().max(240)).max(12),
    warnings: z.array(z.string().trim().max(240)).max(12),
    profile: formatProfileBaseSchema
      .omit({
        schemaVersion: true,
        id: true,
        status: true,
        createdAt: true,
        publishedAt: true,
        basedOn: true,
        renderSpecVersion: true,
        instruction: true,
        summary: true,
        sampleHashes: true,
        metadata: true,
      })
      .strict(),
  })
  .strict();

export type FormatProposal = z.infer<typeof formatProposalSchema>;

export const sampleRecordSchema = z
  .object({
    schemaVersion: z.literal(1),
    id: z.string().regex(/^sample-[a-f0-9]{8}$/),
    fileName: z.string().min(1).max(200),
    relativePath: z.string().min(1).max(300),
    hash: z.string().regex(/^[a-f0-9]{64}$/),
    size: z.number().int().positive(),
    uploadedAt: z.string(),
    status: z.enum(["queued", "processing", "ready", "failed"]),
    error: z.string().max(2000).optional(),
    analysis: z
      .object({
        durationSec: z.number().nonnegative(),
        width: z.number().int().positive(),
        height: z.number().int().positive(),
        fps: z.number().positive(),
        videoCodec: z.string().max(40),
        audioCodec: z.string().max(40).optional(),
        bitrate: z.number().nonnegative(),
        wordCount: z.number().int().nonnegative().optional(),
        speechRateWpm: z.number().nonnegative().optional(),
        pauseCount: z.number().int().nonnegative().optional(),
        estimatedChapters: z.number().int().positive().optional(),
        palette: z.array(z.string().max(20)).max(8).default([]),
        visualNotes: z.string().max(3000).optional(),
        transcriptExcerpt: z.string().max(4000).optional(),
        warnings: z.array(z.string().max(240)).max(12).default([]),
      })
      .optional(),
  })
  .strict();

export type SampleRecord = z.infer<typeof sampleRecordSchema>;

function luminance(hex: string): number | null {
  const match = /^#([0-9a-f]{6})$/i.exec(hex.trim());
  if (!match) return null;
  const value = match[1];
  const rgb = [0, 2, 4].map((offset) => parseInt(value.slice(offset, offset + 2), 16) / 255);
  const linear = rgb.map((channel) =>
    channel <= 0.03928 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4,
  );
  return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2];
}

export function contrastRatio(a: string, b: string): number | null {
  const la = luminance(a);
  const lb = luminance(b);
  if (la === null || lb === null) return null;
  const [light, dark] = la > lb ? [la, lb] : [lb, la];
  return (light + 0.05) / (dark + 0.05);
}
