import type { PlanVariant, VideoSpec } from "../video/spec";
import type { ResearchMeta } from "../research/schema";
import type { VoiceSnapshot } from "../tts/voice";

export type ProjectStage = "planning" | "plan_review" | "producing" | "final_review" | "done";
export type AttemptMode = "initial" | "feedback" | "replan_after_reject";
export type AttemptStatus = "pending" | "running" | "done" | "failed";

export type PostStatus =
  | "queued"
  | "writing_spec"
  | "synthesizing"
  | "rendering"
  | "ready"
  | "approved"
  | "rejected"
  | "failed";

export type QueuedReason = "generate" | "quick_fix" | "retry";

export interface SceneAudio {
  index: number;
  cacheKey: string;
  file: string;
  durationSec: number;
  alignment?: {
    characters: string[];
    starts: number[];
    ends: number[];
  } | null;
}

export interface PlanAttempt {
  id: string;
  version: number;
  mode: AttemptMode;
  feedback: string;
  sourcePostId?: string;
  status: AttemptStatus;
  createdAt: string;
  updatedAt: string;
  variants: PlanVariant[];
  error?: string;
  /** Format profile pinned when this attempt was created. */
  formatVersion?: string;
}

export interface PostReview {
  decision: "approved" | "rejected";
  mode?: "quick_fix" | "replan";
  feedback?: string;
  at: string;
}

export interface Post {
  id: string;
  attemptId: string;
  createdAt: string;
  updatedAt: string;
  variant: PlanVariant;
  status: PostStatus;
  queuedReason: QueuedReason;
  progress: number;
  note: string;
  error?: string;
  spec?: VideoSpec;
  audio?: SceneAudio[];
  voice?: VoiceSnapshot;
  durationSec?: number;
  videoFile?: string;
  posterFile?: string;
  srtFile?: string;
  thumbFiles?: string[];
  review?: PostReview;
  acceptedDir?: string;
  generationAttempt: number;
  cancelRequested?: boolean;
  /** Format profile pinned when this post was created. */
  formatVersion?: string;
}

export interface ProjectEvent {
  at: string;
  message: string;
}

export interface Project {
  id: string;
  idea: string;
  slug: string;
  createdAt: string;
  updatedAt: string;
  stage: ProjectStage;
  attempts: PlanAttempt[];
  activeAttemptId?: string;
  posts: Post[];
  events: ProjectEvent[];
  research?: ResearchMeta;
  /** Default format profile for new attempts/posts in this project. */
  formatVersion?: string;
}

export function formatVersionOf(project: Project): string {
  return project.formatVersion ?? "v1";
}

export function attemptFormatVersion(project: Project, attempt: PlanAttempt): string {
  return attempt.formatVersion ?? formatVersionOf(project);
}

export function postFormatVersion(project: Project, post: Post): string {
  return post.formatVersion ?? formatVersionOf(project);
}

export const PENDING_POST_STATUSES: PostStatus[] = [
  "queued",
  "writing_spec",
  "synthesizing",
  "rendering",
];

export function isPostPending(post: Post): boolean {
  return PENDING_POST_STATUSES.includes(post.status);
}

/** Recompute the project stage from the state of its posts/attempts. */
export function deriveStage(project: Project): ProjectStage {
  if (project.attempts.some((a) => a.status === "pending" || a.status === "running")) {
    return "planning";
  }
  if (project.posts.some(isPostPending)) return "producing";

  const active = project.attempts.find((a) => a.id === project.activeAttemptId);
  const activeHasPosts = project.posts.some((p) => p.attemptId === project.activeAttemptId);
  if (active?.status === "done" && !activeHasPosts) return "plan_review";

  if (project.posts.length === 0) return "plan_review";

  if (project.posts.every((p) => p.status === "approved" || p.status === "rejected")) {
    return "done";
  }
  if (project.posts.some((p) => p.status === "ready" || p.status === "approved")) {
    return "final_review";
  }
  if (project.posts.some((p) => p.status === "failed")) {
    return "final_review";
  }
  return "plan_review";
}
