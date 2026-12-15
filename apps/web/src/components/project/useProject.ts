"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { toast } from "sonner";
import type { ResearchRecord } from "@contracts/types";
import { api, MARKETING } from "@/lib/api";
import { isPostPending, type PlanAttempt, type Post, type Project } from "@/lib/types";

/** Trạng thái của một video đang được dựng (khớp với `isPostPending`). */
export const PENDING = ["queued", "writing_spec", "synthesizing", "rendering"];

/** Gọi API của một dự án + tự làm mới mỗi 1,5 giây. Mọi lời gọi ghi (POST) đi qua `call`. */
export function useProject(id: string, initial: Project, initialResearch: ResearchRecord | null = null) {
  const [project, setProject] = useState<Project>(initial);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [researchRecord, setResearchRecord] = useState<ResearchRecord | null>(initialResearch);

  const activeAttempt = useMemo<PlanAttempt | undefined>(
    () =>
      project.attempts.find((attempt) => attempt.id === project.activeAttemptId) ??
      project.attempts[project.attempts.length - 1],
    [project.attempts, project.activeAttemptId],
  );

  const currentPosts = useMemo<Post[]>(() => {
    const mine = project.posts.filter((post) => post.attemptId === activeAttempt?.id);
    return mine.length ? mine : project.posts;
  }, [project.posts, activeAttempt?.id]);

  const approvedPosts = useMemo(() => project.posts.filter((post) => post.status === "approved"), [project.posts]);

  const hasActiveWork =
    project.attempts.some((attempt) => attempt.status === "pending" || attempt.status === "running") ||
    project.posts.some(isPostPending);

  const hasLegacyTruncation = useMemo(() => {
    const bad = /\.{3,}|…/u;
    return [...project.attempts.flatMap((attempt) => attempt.variants), ...project.posts.map((post) => post.variant)]
      .flatMap((variant) => variant.outline)
      .some((chapter) => bad.test(chapter.narration));
  }, [project.attempts, project.posts]);

  useEffect(() => {
    let alive = true;
    const tick = async () => {
      try {
        const data = await api<{ project: Project }>(`${MARKETING}/projects/${id}`);
        if (alive && data.project) setProject(data.project);
      } catch {
        /* transient network error */
      }
    };
    const timer = setInterval(tick, 1500);
    tick();
    return () => {
      alive = false;
      clearInterval(timer);
    };
  }, [id]);

  const researchAttemptId = project.research?.attemptId;
  const researchStatus = project.research?.status;

  useEffect(() => {
    if (!researchAttemptId || !researchStatus || !["done", "skipped", "failed"].includes(researchStatus)) {
      setResearchRecord(null);
      return;
    }
    let alive = true;
    api<{ record: ResearchRecord | null }>(
      `${MARKETING}/projects/${id}/research?attemptId=${encodeURIComponent(researchAttemptId)}`,
    )
      .then((data) => {
        if (alive) setResearchRecord(data.record ?? null);
      })
      .catch(() => {
        if (alive) setResearchRecord(null);
      });
    return () => {
      alive = false;
    };
  }, [id, researchAttemptId, researchStatus]);

  const copy = useCallback(async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      toast.success("Đã copy vào clipboard");
    } catch {
      toast.error("Trình duyệt không cho phép copy");
    }
  }, []);

  const call = useCallback(
    async (path: string, body?: unknown): Promise<any | null> => {
      if (busy) return null;
      setBusy(path);
      setError("");
      try {
        const data = await api<any>(`${MARKETING}${path}`, { method: "POST", body: body ?? {} });
        if (data.project) setProject(data.project as Project);
        return data;
      } catch (caught) {
        setError(caught instanceof Error ? caught.message : String(caught));
        return null;
      } finally {
        setBusy("");
      }
    },
    [busy],
  );

  /** Chọn phương án để dựng; nếu không chọn gì thì gửi feedback để lên kế hoạch lại. */
  async function submitSelection(selected: number[], feedback: string): Promise<boolean> {
    if (!activeAttempt) return false;
    if (selected.length === 0 && feedback.trim().length < 10) {
      setError("Bạn chưa chọn phương án nào. Hãy chọn ít nhất 1 phương án, hoặc nhập góp ý (tối thiểu 10 ký tự) để hệ thống lên lại kế hoạch.");
      return false;
    }
    const data = await call(`/projects/${id}/select`, {
      attemptId: activeAttempt.id,
      indexes: selected,
      feedback: selected.length ? undefined : feedback.trim(),
    });
    if (!data) return false;
    toast.success(
      data.replanned ? "Đã gửi góp ý — hệ thống đang lên lại kế hoạch." : "Đã chọn phương án — bắt đầu sản xuất video.",
    );
    return true;
  }

  async function replan(text: string): Promise<boolean> {
    const data = await call(`/projects/${id}/plan`, { feedback: text.trim() });
    if (data) toast.success("Đã gửi yêu cầu lên kế hoạch lại.");
    return Boolean(data);
  }

  async function review(
    postId: string,
    decision: "approved" | "rejected",
    mode?: "quick_fix" | "replan",
    text?: string,
  ): Promise<boolean> {
    const data = await call(`/projects/${id}/posts/${postId}/review`, { decision, mode, feedback: text });
    if (data) {
      toast.success(
        decision === "approved"
          ? "Đã duyệt — video đã được lưu."
          : mode === "quick_fix"
            ? "Đang sửa nhanh video theo góp ý."
            : "Đã gửi góp ý — hệ thống sẽ lên kế hoạch lại.",
      );
    }
    return Boolean(data);
  }

  async function retry(postId: string) {
    if (await call(`/projects/${id}/posts/${postId}/retry`)) toast.success("Đã đưa video vào lại hàng đợi.");
  }

  async function cancel(postId: string) {
    if (await call(`/projects/${id}/posts/${postId}/cancel`)) toast.success("Đã yêu cầu huỷ video.");
  }

  return {
    project,
    busy,
    error,
    setError,
    researchRecord,
    activeAttempt,
    currentPosts,
    approvedPosts,
    hasActiveWork,
    hasLegacyTruncation,
    copy,
    submitSelection,
    replan,
    review,
    retry,
    cancel,
  };
}

/** Older project.json files may still carry developer-facing wording. */
export function friendlyText(text: string): string {
  return text
    .replace(/Agent 01/g, "Hệ thống")
    .replace(/Agent 02/g, "Hệ thống")
    .replace(/Đang render/g, "Đang dựng video")
    .replace(/Đã render xong/g, "Đã dựng xong")
    .replace(/Render thất bại/g, "Dựng video thất bại")
    .replace(/output\/accepted\/[^\s"]*/g, "thư mục đã lưu")
    .replace(/\baccepted_post\b/g, "thư mục đã lưu")
    .replace(/\breplan\b/gi, "lên kế hoạch lại");
}

export function fmtDuration(seconds?: number | null): string {
  if (!seconds) return "—";
  const s = Math.round(seconds);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

export function hashtagText(tags: string[]): string[] {
  return tags.map((tag) => (tag.startsWith("#") ? tag : `#${tag}`));
}
