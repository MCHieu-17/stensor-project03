import type { PlanVariant, ResearchMeta, SceneAudio as ContractAudio, VideoSpec, VoiceSnapshot } from "@contracts/types";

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

export type SceneAudio = ContractAudio;

export interface PlanAttempt {
  id: string;
  version: number;
  mode: AttemptMode;
  feedback: string;
  sourcePostId?: string | null;
  status: AttemptStatus;
  createdAt: string;
  updatedAt: string;
  variants: PlanVariant[];
  error?: string | null;
  /** Format profile pinned when this attempt was created. */
  formatVersion?: string | null;
}

export interface PostReview {
  decision: "approved" | "rejected";
  mode?: "quick_fix" | "replan" | null;
  feedback?: string | null;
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
  error?: string | null;
  spec?: VideoSpec | null;
  audio?: SceneAudio[] | null;
  voice?: VoiceSnapshot | null;
  durationSec?: number | null;
  videoFile?: string | null;
  posterFile?: string | null;
  srtFile?: string | null;
  thumbFiles?: string[] | null;
  videoUrl?: string | null;
  posterUrl?: string | null;
  srtUrl?: string | null;
  thumbUrls?: Array<string | null> | null;
  acceptedUrls?: Record<"video" | "thumbnail" | "subtitles" | "description" | "caption", string | null> | null;
  review?: PostReview | null;
  acceptedDir?: string | null;
  generationAttempt: number;
  cancelRequested?: boolean | null;
  /** Format profile pinned when this post was created. */
  formatVersion?: string | null;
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
  activeAttemptId?: string | null;
  posts: Post[];
  events: ProjectEvent[];
  research?: ResearchMeta | null;
  /** Default format profile for new attempts/posts in this project. */
  formatVersion?: string | null;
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
