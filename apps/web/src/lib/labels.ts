import type { PlanVariant } from "@contracts/types";
import type { PostStatus, ProjectStage } from "./types";

export type Platform = NonNullable<PlanVariant["captions"]>[number]["platform"];

export const STAGE_LABEL: Record<ProjectStage, string> = {
  planning: "Viết phương án",
  plan_review: "Chọn phương án",
  producing: "Tạo video",
  final_review: "Duyệt video",
  done: "Hoàn tất",
};

export const STAGE_ORDER: ProjectStage[] = [
  "planning",
  "plan_review",
  "producing",
  "final_review",
  "done",
];

export const POST_STATUS_LABEL: Record<PostStatus, string> = {
  queued: "Trong hàng đợi",
  writing_spec: "Thiết kế hình ảnh",
  synthesizing: "Tạo giọng đọc",
  rendering: "Đang dựng video",
  ready: "Chờ duyệt",
  approved: "Đã duyệt",
  rejected: "Cần sửa",
  failed: "Lỗi",
};

/** Video chỉ có một bản; nền tảng chỉ quyết định caption đi kèm. */
export const PLATFORM_ORDER: Platform[] = ["tiktok", "reels", "shorts"];

export const PLATFORM_LABEL: Record<Platform, string> = {
  tiktok: "TikTok",
  reels: "Instagram Reels",
  shorts: "YouTube Shorts",
};

export const PLATFORM_SHORT: Record<Platform, string> = {
  tiktok: "TikTok",
  reels: "Reels",
  shorts: "Shorts",
};
