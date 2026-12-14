import { z } from "zod";

/* ------------------------------------------------------------------ */
/* Policy + decision (Agent 00)                                        */
/* ------------------------------------------------------------------ */

export const researchPolicySchema = z.enum(["auto", "always", "off"]);
export type ResearchPolicy = z.infer<typeof researchPolicySchema>;

const decisionFields = {
  needsSearch: z.boolean(),
  reason: z.string().trim().min(3).max(400),
  confidence: z.enum(["high", "medium", "low"]).default("medium"),
  queries: z
    .array(
      z.object({
        q: z.string().trim().min(3).max(180),
        lang: z.enum(["vi", "en"]).default("vi"),
        topic: z.enum(["general", "news"]).default("general"),
        timeRange: z.enum(["day", "week", "month", "year", "any"]).default("any"),
        purpose: z.string().trim().max(160).optional(),
      }),
    )
    .max(4)
    .default([]),
  mustVerify: z.array(z.string().trim().max(180)).max(4).default([]),
};

export const researchDecisionSchema = z
  .object(decisionFields)
  .superRefine((value, ctx) => {
    if (value.needsSearch && value.queries.length === 0) {
      ctx.addIssue({
        code: "custom",
        message: "needsSearch=true phải có ít nhất 1 query.",
        path: ["queries"],
      });
    }
  });

/**
 * Models occasionally omit `needsSearch` when they return queries anyway.
 * Accept that wire shape, infer the boolean, and normalize before enforcing
 * policy. This avoids an unnecessary JSON-repair round on every such reply.
 */
export const researchDecisionWireSchema = z.object({
  ...decisionFields,
  needsSearch: z.boolean().optional(),
});

export type ResearchDecision = z.infer<typeof researchDecisionSchema>;

/* ------------------------------------------------------------------ */
/* Structured brief (summarizer)                                       */
/* ------------------------------------------------------------------ */

const briefFields = {
  summary: z.string().trim().min(10).max(900),
  facts: z
    .array(
      z.object({
        claim: z.string().trim().min(8).max(260),
        detail: z.string().trim().max(500).optional(),
        sourceIds: z.array(z.string().trim().max(20)).min(1).max(5),
        confidence: z.enum(["high", "medium", "low"]).default("medium"),
      }),
    )
    .max(10)
    .default([]),
  numbers: z
    .array(
      z.object({
        value: z.string().trim().min(1).max(40),
        unit: z.string().trim().max(40).optional(),
        context: z.string().trim().max(200),
        asOf: z.string().trim().max(24).optional(),
        confidence: z.enum(["high", "medium", "low"]).default("medium"),
        sourceIds: z.array(z.string().trim().max(20)).min(1).max(5),
      }),
    )
    .max(8)
    .default([]),
  timeline: z
    .array(
      z.object({
        date: z.string().trim().max(24),
        event: z.string().trim().max(220),
        sourceIds: z.array(z.string().trim().max(20)).min(1).max(5),
      }),
    )
    .max(6)
    .default([]),
  caveats: z.array(z.string().trim().max(240)).max(5).default([]),
};

export const researchBriefSchema = z.object(briefFields);
export type ResearchBrief = z.infer<typeof researchBriefSchema>;

/* ------------------------------------------------------------------ */
/* Sources + stored bundle                                             */
/* ------------------------------------------------------------------ */

export const researchSourceSchema = z.object({
  id: z.string().trim().min(1).max(20),
  title: z.string().trim().max(200),
  url: z.string().trim().max(600),
  publisher: z.string().trim().min(1).max(80),
  publishedAt: z.string().trim().max(40).optional(),
  score: z.number().min(0).max(1).default(0),
});

export type ResearchSource = z.infer<typeof researchSourceSchema>;

export const researchBundleSchema = z.object({
  version: z.literal(1),
  decision: researchDecisionSchema,
  provider: z.string().trim().min(1).max(40),
  queries: z.array(z.string().trim().max(160)).max(6),
  createdAt: z.string().trim().min(1).max(40),
  ...briefFields,
  sources: z.array(researchSourceSchema).max(12),
  credits: z.number().min(0).optional(),
  cached: z.boolean().optional(),
});

export type ResearchBundle = z.infer<typeof researchBundleSchema>;

export const researchRecordSchema = z.object({
  version: z.literal(1),
  decision: researchDecisionSchema,
  bundle: researchBundleSchema.optional(),
  createdAt: z.string().trim().min(1).max(40),
});

export type ResearchRecord = z.infer<typeof researchRecordSchema>;

/* ------------------------------------------------------------------ */
/* Project metadata                                                    */
/* ------------------------------------------------------------------ */

export type ResearchStatus = "pending" | "running" | "done" | "skipped" | "failed";

export interface ResearchMeta {
  policy: ResearchPolicy;
  status: ResearchStatus;
  needsSearch?: boolean;
  reason?: string;
  sourceCount?: number;
  credits?: number;
  cached?: boolean;
  attemptId?: string;
  at?: string;
  error?: string;
}
