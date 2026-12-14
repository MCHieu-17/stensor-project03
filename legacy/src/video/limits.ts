import v1 from "../../content/formats/v1.json";

/** Content limits used by lint/normalize/prompts. */
export type PlanLimits = {
  chapters: number;
  wordsPerSecond: number;
  narrationWordsMin: number;
  narrationWordsMax: number;
  narrationWordsTotalMin: number;
  narrationWordsTotalMax: number;
  lastChapterWordsMin: number;
  captionCharsMax: number;
  postCaptionWordsMax: number;
  postCaptionCharsMax: number;
  angleCharsMax: number;
  titleCharsMax: number;
  hookCharsMax: number;
  whyItWorksCharsMax: number;
  visualIdeaCharsMax: number;
  chapterLabelMax: number;
  sourceCharsMax: number;
  durationSecMin: number;
  durationSecMax: number;
};

export const DEFAULT_PLAN_LIMITS: PlanLimits = {
  ...(v1.limits as Omit<PlanLimits, "wordsPerSecond">),
  wordsPerSecond: v1.timing.wordsPerSecond,
};

/** Merges a versioned profile's timing into the content limits. */
export function limitsForProfile(profile: {
  limits: Omit<PlanLimits, "wordsPerSecond">;
  timing: { wordsPerSecond: number };
}): PlanLimits {
  return { ...profile.limits, wordsPerSecond: profile.timing.wordsPerSecond };
}
