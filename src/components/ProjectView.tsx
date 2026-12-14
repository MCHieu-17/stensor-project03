"use client";

import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
import { DeleteProjectButton } from "@/components/DeleteProjectButton";
import { ResearchPanel } from "@/components/ResearchPanel";
import type { ResearchMeta, ResearchRecord } from "@/research/schema";
import { displayVoice } from "@/tts/display";
import { isPostPending, type PlanAttempt, type Post, type Project } from "@/core/types";
import type { TtsSettings } from "@/core/settings";
import {
  PLATFORM_LABEL,
  POST_STATUS_LABEL,
  POST_STATUS_TONE,
  STAGE_LABEL,
  STAGE_ORDER,
} from "@/core/labels";

type Props = {
  id: string;
  initial: Project;
  settings: TtsSettings;
  initialResearch?: ResearchRecord | null;
};

const PENDING = ["queued", "writing_spec", "synthesizing", "rendering"];

function fmtDuration(seconds?: number | null): string {
  if (!seconds) return "—";
  const s = Math.round(seconds);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

function mediaUrl(projectId: string, file?: string | null): string {
  if (!file) return "";
  return `/api/media?p=${encodeURIComponent(projectId)}/${file
    .split("/")
    .map(encodeURIComponent)
    .join("/")}`;
}

function acceptedUrl(dir: string, file = "video.mp4"): string {
  return `/api/media?a=${encodeURIComponent(dir)}/${encodeURIComponent(file)}`;
}

function copyText(text: string): Promise<void> {
  return navigator.clipboard.writeText(text);
}

/** Older project.json files may still carry developer-facing wording. */
function friendlyText(text: string): string {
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

export function ProjectView({ id, initial, settings, initialResearch = null }: Props) {
  const [project, setProject] = useState<Project>(initial);
  const [selected, setSelected] = useState<number[]>([]);
  const [feedback, setFeedback] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");
  const [researchRecord, setResearchRecord] = useState<ResearchRecord | null>(initialResearch);
  const toastTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const activeAttempt = useMemo<PlanAttempt | undefined>(() => {
    return (
      project.attempts.find((attempt) => attempt.id === project.activeAttemptId) ??
      project.attempts[project.attempts.length - 1]
    );
  }, [project.attempts, project.activeAttemptId]);

  const currentPosts = useMemo(() => {
    const mine = project.posts.filter((post) => post.attemptId === activeAttempt?.id);
    return mine.length ? mine : project.posts;
  }, [project.posts, activeAttempt?.id]);

  const approvedPosts = project.posts.filter((post) => post.status === "approved");
  const hasActiveWork =
    project.attempts.some((attempt) => attempt.status === "pending" || attempt.status === "running") ||
    project.posts.some(isPostPending);
  const hasLegacyTruncation = useMemo(() => {
    const bad = /\.{3,}|\u2026/u;
    return [...project.attempts.flatMap((attempt) => attempt.variants), ...project.posts.map((post) => post.variant)]
      .flatMap((variant) => variant.outline)
      .some((chapter) => bad.test(chapter.narration));
  }, [project.attempts, project.posts]);

  useEffect(() => {
    let alive = true;
    const tick = async () => {
      try {
        const res = await fetch(`/api/projects/${id}`, { cache: "no-store" });
        if (!res.ok) return;
        const data = await res.json();
        if (alive && data.project) setProject(data.project as Project);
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

  useEffect(() => {
    setSelected([]);
    setFeedback("");
  }, [activeAttempt?.id]);

  const researchAttemptId = project.research?.attemptId;
  const researchStatus = project.research?.status;

  useEffect(() => {
    if (
      !researchAttemptId ||
      !researchStatus ||
      !["done", "skipped", "failed"].includes(researchStatus)
    ) {
      setResearchRecord(null);
      return;
    }

    let alive = true;
    fetch(
      `/api/projects/${id}/research?attemptId=${encodeURIComponent(researchAttemptId)}`,
      { cache: "no-store" },
    )
      .then(async (res) => {
        if (!res.ok) return null;
        const data = await res.json().catch(() => ({}));
        return (data.research ?? null) as ResearchRecord | null;
      })
      .then((record) => {
        if (alive) setResearchRecord(record);
      })
      .catch(() => {
        if (alive) setResearchRecord(null);
      });

    return () => {
      alive = false;
    };
  }, [id, researchAttemptId, researchStatus]);

  function notify(message: string) {
    setToast(message);
    if (toastTimer.current) clearTimeout(toastTimer.current);
    toastTimer.current = setTimeout(() => setToast(""), 2200);
  }

  async function copy(text: string) {
    try {
      await copyText(text);
      notify("Đã copy vào clipboard");
    } catch {
      notify("Trình duyệt không cho phép copy");
    }
  }

  async function call(url: string, body?: unknown): Promise<any | null> {
    if (busy) return null;
    setBusy(url);
    setError("");
    try {
      const res = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: body === undefined ? undefined : JSON.stringify(body),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.error ?? "Có lỗi xảy ra.");
      if (data.project) setProject(data.project as Project);
      return data;
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
      return null;
    } finally {
      setBusy("");
    }
  }

  async function submitSelection() {
    if (!activeAttempt) return;
    if (selected.length === 0 && feedback.trim().length < 10) {
      setError(
        "Bạn chưa chọn phương án nào. Hãy chọn ít nhất 1 phương án, hoặc nhập feedback (tối thiểu 10 ký tự) để hệ thống lên lại kế hoạch.",
      );
      return;
    }
    const data = await call(`/api/projects/${id}/select`, {
      attemptId: activeAttempt.id,
      indexes: selected,
      feedback: selected.length ? undefined : feedback.trim(),
    });
    if (data) {
      setSelected([]);
      setFeedback("");
      notify(
        data.replanned
          ? "Đã gửi feedback — hệ thống đang lên lại kế hoạch."
          : "Đã chọn phương án — bắt đầu sản xuất video.",
      );
    }
  }

  async function replanWithFeedback(text: string) {
    const data = await call(`/api/projects/${id}/plan`, { feedback: text.trim() });
    if (data) {
      setFeedback("");
      notify("Đã gửi yêu cầu lên kế hoạch lại.");
    }
  }

  async function review(
    postId: string,
    decision: "approved" | "rejected",
    mode?: "quick_fix" | "replan",
    text?: string,
  ) {
    const data = await call(`/api/projects/${id}/posts/${postId}/review`, {
      decision,
      mode,
      feedback: text,
    });
    if (data) {
      notify(
        decision === "approved"
          ? "Đã duyệt — video đã được lưu."
          : mode === "quick_fix"
            ? "Đang sửa nhanh video theo feedback."
            : "Đã gửi feedback — hệ thống sẽ lên kế hoạch lại.",
      );
    }
  }

  async function retry(postId: string) {
    const data = await call(`/api/projects/${id}/posts/${postId}/retry`);
    if (data) notify("Đã đưa video vào lại hàng đợi.");
  }

  async function cancel(postId: string) {
    const data = await call(`/api/projects/${id}/posts/${postId}/cancel`);
    if (data) notify("Đã yêu cầu huỷ video.");
  }

  const stageIndex = STAGE_ORDER.indexOf(project.stage);

  return (
    <div>
      <Link href="/" className="back-link">
        ← Tất cả dự án
      </Link>

      {hasLegacyTruncation ? (
        <div className="alert" style={{ marginBottom: 18 }}>
          <div>
            <strong>Kịch bản cũ còn câu bị cắt bằng dấu ba chấm</strong>
            Đây là dữ liệu từ trước khi luật mới được áp dụng. Hãy lên kế hoạch lại nếu muốn video mới
            có câu hoàn chỉnh; video đã dựng vẫn giữ nguyên.
          </div>
        </div>
      ) : null}

      <div className="page-head">
        <div>
          <h1>{project.idea}</h1>
          <div className="project-meta" style={{ marginTop: 12 }}>
            <span className="badge coral">{STAGE_LABEL[project.stage]}</span>
            <Link href="/voices" className="badge blue" title="Đổi giọng đọc mặc định">
              {settings.provider === "local"
                ? `Giọng: ${settings.engine} · ${displayVoice(settings.voice)}`
                : "Giọng: ElevenLabs"}
            </Link>
            {activeAttempt ? <span className="mono">v{activeAttempt.version}</span> : null}
            <Link href="/formats" className="badge" title="Luật định dạng của dự án">
              Định dạng {activeAttempt?.formatVersion ?? project.formatVersion ?? "v1"}
            </Link>
            {project.research?.status === "done" && project.research.sourceCount ? (
              <span className="badge teal" title="Số nguồn đã tham khảo">
                {project.research.sourceCount} nguồn
              </span>
            ) : null}
            <span className="mono">{project.posts.length} video</span>
            {approvedPosts.length ? (
              <span className="mono" style={{ color: "var(--teal)" }}>
                {approvedPosts.length} đã duyệt
              </span>
            ) : null}
          </div>
        </div>
        <div style={{ display: "grid", gap: 10, justifyItems: "end" }}>
          <Stepper stageIndex={stageIndex} />
          <DeleteProjectButton
            projectId={project.id}
            idea={project.idea}
            variant="button"
            disabled={hasActiveWork}
            disabledReason="Không thể xoá khi dự án đang chạy"
            redirectToHome
          />
        </div>
      </div>

      {error ? (
        <div className="alert" style={{ marginBottom: 16 }} role="alert">
          <div style={{ flex: 1 }}>
            <strong>Có lỗi</strong>
            <div style={{ whiteSpace: "pre-wrap" }}>{error}</div>
          </div>
          <button className="link-btn" onClick={() => setError("")}>
            Đóng
          </button>
        </div>
      ) : null}

      {project.stage === "planning" ? (
        <PlanningPanel
          attempt={activeAttempt}
          research={project.research}
          feedback={feedback}
          setFeedback={setFeedback}
          busy={busy}
          onRetry={() => replanWithFeedback(feedback)}
        />
      ) : null}

      {project.stage === "plan_review" ? (
        activeAttempt && activeAttempt.status === "failed" ? (
          <FailedPlanPanel
            attempt={activeAttempt}
            feedback={feedback}
            setFeedback={setFeedback}
            busy={busy}
            onRetry={() => replanWithFeedback(feedback)}
          />
        ) : activeAttempt?.variants.length ? (
          <>
            <div className="section-head" style={{ marginTop: 6 }}>
              <div>
                <h2>Hệ thống đề xuất {activeAttempt.variants.length} hướng</h2>
                <p className="lede" style={{ marginTop: 4 }}>
                  Chọn một hoặc nhiều phương án để sản xuất. Không chọn thì bắt buộc gửi feedback để
                  hệ thống lên lại.
                </p>
              </div>
              <span className="badge blue">v{activeAttempt.version}</span>
            </div>

            {activeAttempt.error ? (
              <div className="alert warn" style={{ marginBottom: 16 }}>
                <div>
                  <strong>Một số phương án chưa đạt kiểm tra</strong>
                  <div style={{ whiteSpace: "pre-wrap" }}>{activeAttempt.error}</div>
                </div>
              </div>
            ) : null}

            {researchRecord?.bundle ? (
              <ResearchPanel record={researchRecord} />
            ) : researchRecord?.decision.needsSearch ? (
              <div className="research-note">
                <strong>Chưa tìm được thông tin mới.</strong> Kịch bản được viết từ kiến thức
                sẵn có.
              </div>
            ) : researchRecord ? (
              <div className="research-note">
                <strong>Không cần dữ liệu mới.</strong> {researchRecord.decision.reason}
              </div>
            ) : null}

            <div className="plan-grid">
              {activeAttempt.variants.map((variant, index) => (
                <PlanCard
                  key={index}
                  index={index}
                  variant={variant}
                  selected={selected.includes(index)}
                  onToggle={() =>
                    setSelected((current) =>
                      current.includes(index)
                        ? current.filter((item) => item !== index)
                        : [...current, index].sort((a, b) => a - b),
                    )
                  }
                  onCopy={copy}
                />
              ))}
            </div>

            <div className="sticky-bar">
              <div>
                <div className="count">
                  Đã chọn {selected.length}/{activeAttempt.variants.length} phương án
                </div>
                <div className="hint">
                  {selected.length
                    ? "Video sẽ được dựng lần lượt, có thể mất vài phút mỗi video."
                    : "Chưa chọn phương án nào — cần feedback để lên kế hoạch lại."}
                </div>
              </div>

              {selected.length === 0 ? (
                <div style={{ flex: 1, maxWidth: 520 }}>
                  <textarea
                    className="input"
                    placeholder="Vì sao 3 phương án này chưa ổn? Bạn muốn hướng nào? (bắt buộc)"
                    value={feedback}
                    onChange={(event) => setFeedback(event.target.value)}
                    style={{ minHeight: 66 }}
                  />
                </div>
              ) : null}

              <div className="sticky-actions">
                <button
                  className={selected.length ? "btn btn-primary" : "btn"}
                  onClick={submitSelection}
                  disabled={Boolean(busy) || (selected.length === 0 && feedback.trim().length < 10)}
                >
                  {busy ? <span className="spinner" /> : null}
                  {selected.length
                    ? `Tạo ${selected.length} video`
                    : "Gửi feedback & lên lại"}
                </button>
              </div>
            </div>
          </>
        ) : (
          <div className="card empty">
            Chưa có phương án nào.{" "}
            <button className="link-btn" onClick={() => replanWithFeedback(feedback)}>
              Thử lại
            </button>
          </div>
        )
      ) : null}

      {project.stage === "producing" ? (
        <>
          <div className="section-head" style={{ marginTop: 6 }}>
            <div>
              <h2>Đang sản xuất</h2>
              <p className="lede" style={{ marginTop: 4 }}>
                Hệ thống đang viết lời, thu giọng đọc và dựng video. Trang tự cập nhật mỗi 1,5
                giây.
              </p>
            </div>
            <span className="badge coral">
              {currentPosts.filter((post) => PENDING.includes(post.status)).length} đang chạy
            </span>
          </div>
          <div className="post-list">
            {currentPosts.map((post) => (
              <PostCard
                key={post.id}
                projectId={id}
                post={post}
                busy={busy}
                onCopy={copy}
                onReview={review}
                onRetry={retry}
                onCancel={cancel}
              />
            ))}
          </div>
        </>
      ) : null}

      {project.stage === "final_review" ? (
        <>
          <div className="section-head" style={{ marginTop: 6 }}>
            <div>
              <h2>Duyệt video cuối</h2>
              <p className="lede" style={{ marginTop: 4 }}>
                Duyệt để lưu video. Nếu chưa ổn, chọn sửa nhanh (giữ kịch bản) hoặc lên kế hoạch
                lại.
              </p>
            </div>
            <span className="badge yellow">
              {currentPosts.filter((post) => post.status === "ready").length} chờ duyệt
            </span>
          </div>
          <div className="post-list">
            {currentPosts.map((post) => (
              <PostCard
                key={post.id}
                projectId={id}
                post={post}
                busy={busy}
                onCopy={copy}
                onReview={review}
                onRetry={retry}
                onCancel={cancel}
              />
            ))}
          </div>

          {approvedPosts.length ? (
            <div className="alert success" style={{ marginTop: 18 }}>
              <div>
                <strong>{approvedPosts.length} video đã được duyệt</strong>
                Các video này đã được lưu và không bị ảnh hưởng bởi các bước sau.
              </div>
            </div>
          ) : null}
        </>
      ) : null}

      {project.stage === "done" ? (
        <>
          <div className="card card-pad" style={{ marginBottom: 18 }}>
            <div className="row-between">
              <div>
                <h2>Đã lưu {approvedPosts.length} video</h2>
                <p className="lede" style={{ marginTop: 6 }}>
                  Mỗi video đi kèm thumbnail, phụ đề và nội dung đăng bài, sẵn sàng để tải về.
                </p>
              </div>
              <Link className="btn btn-primary" href="/">
                Tạo dự án mới
              </Link>
            </div>
          </div>
          <div className="post-list">
            {approvedPosts.map((post) => (
              <PostCard
                key={post.id}
                projectId={id}
                post={post}
                busy={busy}
                onCopy={copy}
                onReview={review}
                onRetry={retry}
                onCancel={cancel}
              />
            ))}
          </div>
        </>
      ) : null}

      <details className="event-log">
        <summary>Nhật ký hoạt động ({project.events.length})</summary>
        <ul>
          {[...project.events].reverse().map((event, index) => (
            <li key={index}>
              <time>{new Date(event.at).toLocaleTimeString("vi-VN")}</time>
              <span>{friendlyText(event.message)}</span>
            </li>
          ))}
        </ul>
      </details>

      {toast ? <div className="toast">{toast}</div> : null}
      {busy ? (
        <div className="toast" style={{ bottom: 80 }}>
          <span className="spinner" style={{ borderTopColor: "#fff", marginRight: 8 }} />
          Đang xử lý…
        </div>
      ) : null}
    </div>
  );
}

/* ------------------------------------------------------------------ */

function Stepper({ stageIndex }: { stageIndex: number }) {
  return (
    <div className="stepper">
      {STAGE_ORDER.map((stage, index) => {
        const state = index < stageIndex ? "done" : index === stageIndex ? "active" : "";
        return (
          <div key={stage} className={`step ${state}`}>
            <span className="num">{index < stageIndex ? "✓" : index + 1}</span>
            {STAGE_LABEL[stage]}
          </div>
        );
      })}
    </div>
  );
}

function PlanningPanel({
  attempt,
  research,
  feedback,
  setFeedback,
  busy,
  onRetry,
}: {
  attempt?: PlanAttempt;
  research?: ResearchMeta;
  feedback: string;
  setFeedback: (value: string) => void;
  busy: string;
  onRetry: () => void;
}) {
  const failed = attempt?.status === "failed";
  return (
    <div className="card card-pad" style={{ display: "grid", gap: 16 }}>
      {failed ? (
        <>
          <div className="alert">
            <div>
              <strong>Không tạo được kế hoạch</strong>
              <div className="small" style={{ marginTop: 6 }}>
                Hệ thống chưa thể hoàn tất bước này.
              </div>
              <details className="outline" style={{ marginTop: 8 }}>
                <summary>Chi tiết lỗi</summary>
                <div className="mono" style={{ whiteSpace: "pre-wrap", marginTop: 6 }}>
                  {attempt?.error ?? "Không rõ nguyên nhân."}
                </div>
              </details>
            </div>
          </div>
          <div className="feedback">
            <span className="mono">Feedback thêm (tuỳ chọn)</span>
            <textarea
              className="input"
              value={feedback}
              onChange={(event) => setFeedback(event.target.value)}
              placeholder="Ví dụ: bám sát ví dụ đời thường hơn, đừng dùng từ chuyên môn…"
            />
          </div>
          <div>
            <button className="btn btn-primary" onClick={onRetry} disabled={Boolean(busy)}>
              Thử lại
            </button>
          </div>
        </>
      ) : (
        <>
          <div className="running">
            <span className="spinner" />
            <span>
              {attempt?.status === "pending"
                ? "Đang xếp hàng xử lý"
                : research?.status === "running"
                  ? research.needsSearch === true
                    ? "Đang tìm thông tin mới trên web"
                    : "Đang kiểm tra thông tin"
                  : "Đang viết 3 phương án"}
              <span className="dots" />
            </span>
          </div>
          <p className="lede" style={{ margin: 0 }}>
            Nếu trạng thái đứng yên quá lâu, hãy tải lại trang hoặc thử lại sau ít phút.
          </p>
          <div className="divider" />
          <div className="mono">
            v{attempt?.version ?? 1} ·{" "}
            {attempt?.mode === "replan_after_reject" ? "lên lại sau từ chối" : "kế hoạch"}
          </div>
        </>
      )}
    </div>
  );
}

function FailedPlanPanel({
  attempt,
  feedback,
  setFeedback,
  busy,
  onRetry,
}: {
  attempt: PlanAttempt;
  feedback: string;
  setFeedback: (value: string) => void;
  busy: string;
  onRetry: () => void;
}) {
  return (
    <div className="card card-pad" style={{ display: "grid", gap: 14 }}>
      <div className="alert">
        <div>
          <strong>Không tạo được kế hoạch</strong>
          <details className="outline" style={{ marginTop: 8 }}>
            <summary>Chi tiết lỗi</summary>
            <div className="mono" style={{ whiteSpace: "pre-wrap", marginTop: 6 }}>
              {attempt.error}
            </div>
          </details>
        </div>
      </div>
      <textarea
        className="input"
        placeholder="Góp ý thêm cho lần thử tiếp theo (tuỳ chọn)"
        value={feedback}
        onChange={(event) => setFeedback(event.target.value)}
      />
      <div>
        <button className="btn btn-primary" onClick={onRetry} disabled={Boolean(busy)}>
          Thử lại
        </button>
      </div>
    </div>
  );
}

function PlanCard({
  variant,
  index,
  selected,
  onToggle,
  onCopy,
}: {
  variant: PlanAttempt["variants"][number];
  index: number;
  selected: boolean;
  onToggle: () => void;
  onCopy: (text: string) => void;
}) {
  const full = `${variant.caption}\n\n${variant.hashtags.join(" ")}`;
  return (
    <article
      className={`card plan-card ${selected ? "selected" : ""}`}
      onClick={onToggle}
      role="checkbox"
      aria-checked={selected}
      tabIndex={0}
      onKeyDown={(event) => {
        if (event.key === " " || event.key === "Enter") {
          event.preventDefault();
          onToggle();
        }
      }}
    >
      <div className="select-mark">{selected ? "✓" : ""}</div>

      <div className="plan-top">
        <span className="badge blue">{PLATFORM_LABEL[variant.platform]}</span>
        <span className="badge">~{variant.estDurationSec}s</span>
      </div>

      <div className="mono">Phương án {index + 1}</div>
      <div className="plan-title">{variant.title}</div>
      <div className="plan-hook">“{variant.hook}”</div>
      <div className="plan-caption">{variant.caption}</div>

      <div className="hashtags">
        {variant.hashtags.map((tag) => (
          <span key={tag}>{tag.startsWith("#") ? tag : `#${tag}`}</span>
        ))}
      </div>

      <div className="copy-line">
        <span className="mono">
          {variant.outline.length} chương · {variant.caption.trim().split(/\s+/).filter(Boolean).length}{" "}
          từ caption · {variant.angle}
        </span>
        <button
          type="button"
          className="btn btn-ghost btn-sm"
          onClick={(event) => {
            event.stopPropagation();
            onCopy(full);
          }}
        >
          Copy caption
        </button>
      </div>

      <details className="outline" onClick={(event) => event.stopPropagation()}>
        <summary>Xem dàn ý</summary>
        <ol>
          {variant.outline.map((chapter, chapterIndex) => (
            <li key={chapterIndex}>
              <strong>{chapter.label}</strong>
              {chapter.narration}
              {chapter.source ? (
                <span className="mono" style={{ display: "block", marginTop: 3 }}>
                  Nguồn: {chapter.source}
                </span>
              ) : null}
            </li>
          ))}
        </ol>
      </details>

      <div className="plan-why">Vì sao hiệu quả: {variant.whyItWorks}</div>
    </article>
  );
}

function PostCard({
  projectId,
  post,
  busy,
  onCopy,
  onReview,
  onRetry,
  onCancel,
}: {
  projectId: string;
  post: Post;
  busy: string;
  onCopy: (text: string) => void;
  onReview: (
    postId: string,
    decision: "approved" | "rejected",
    mode?: "quick_fix" | "replan",
    feedback?: string,
  ) => void;
  onRetry: (postId: string) => void;
  onCancel: (postId: string) => void;
}) {
  const [mode, setMode] = useState<null | "quick_fix" | "replan">(null);
  const [feedback, setFeedback] = useState("");

  const pending = PENDING.includes(post.status);
  const approved = post.status === "approved" && Boolean(post.acceptedDir);
  const video = approved
    ? acceptedUrl(post.acceptedDir ?? "", "video.mp4")
    : mediaUrl(projectId, post.videoFile);
  const poster = approved
    ? acceptedUrl(post.acceptedDir ?? "", "thumbnail.jpg")
    : mediaUrl(projectId, post.posterFile);
  const caption = `${post.variant.caption}\n\n${post.variant.hashtags
    .map((tag) => (tag.startsWith("#") ? tag : `#${tag}`))
    .join(" ")}`;

  return (
    <article className="card post-card">
      <div>
        <div className="video-frame">
          {video ? (
            <video src={video} controls poster={poster || undefined} preload="metadata" />
          ) : poster ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={poster} alt="" />
          ) : (
            <div className="video-placeholder">
              <span className="spinner" style={{ borderTopColor: "#f2ede1" }} />
              {POST_STATUS_LABEL[post.status]}
            </div>
          )}
        </div>
        {post.thumbFiles?.length ? (
          <div className="thumb-row" style={{ marginTop: 10 }}>
            {post.thumbFiles.map((file, index) => (
              // eslint-disable-next-line @next/next/no-img-element
              <a
                key={file}
                href={mediaUrl(projectId, file)}
                target="_blank"
                rel="noreferrer"
                title={`Ảnh kiểm tra ${index + 1}`}
              >
                <img src={mediaUrl(projectId, file)} alt={`QA ${index + 1}`} />
              </a>
            ))}
          </div>
        ) : null}
      </div>

      <div className="post-body">
        <div className="post-head">
          <div>
            <div className="post-meta project-meta" style={{ marginBottom: 8 }}>
              <span className="badge blue">{PLATFORM_LABEL[post.variant.platform]}</span>
              <span className={`badge ${POST_STATUS_TONE[post.status]}`}>
                {POST_STATUS_LABEL[post.status]}
              </span>
              {post.voice ? (
                <span className="badge" title="Giọng đã dùng khi sinh video">
                  {displayVoice(post.voice.voice)}
                </span>
              ) : null}
              <span className="mono">{fmtDuration(post.durationSec)}</span>
            </div>
            <div className="post-title">{post.variant.title}</div>
          </div>
        </div>

        {pending ? (
          <div className="progress-row">
            <div className="row-between">
              <span className="mono">{friendlyText(post.note || "Đang xử lý")}</span>
              <span className="mono">{Math.round(post.progress * 100)}%</span>
            </div>
            <div className="progress-track">
              <div className="progress-fill" style={{ width: `${Math.max(3, post.progress * 100)}%` }} />
            </div>
            <div className="post-actions">
              <button
                className="btn btn-ghost btn-sm"
                onClick={() => onCancel(post.id)}
                disabled={Boolean(busy)}
              >
                Huỷ
              </button>
            </div>
          </div>
        ) : null}

        {post.status === "ready" ? (
          <>
            <div className="row-between">
              <span className="mono">Caption & hashtag</span>
              <button className="btn btn-ghost btn-sm" onClick={() => onCopy(caption)}>
                Copy để đăng
              </button>
            </div>
            <div className="post-caption">{post.variant.caption}</div>
            <div className="hashtags">
              {post.variant.hashtags.map((tag) => (
                <span key={tag}>{tag.startsWith("#") ? tag : `#${tag}`}</span>
              ))}
            </div>

            {mode ? (
              <div className="review-panel">
                <div className="mono">
                  {mode === "quick_fix"
                    ? "Sửa nhanh — giữ nguyên lời thoại, chỉ đổi hình ảnh"
                    : "Lên kế hoạch lại — hệ thống viết 3 phương án mới"}
                </div>
                <textarea
                  className="input"
                  placeholder="Bạn muốn sửa gì? Càng cụ thể càng tốt (tối thiểu 10 ký tự)."
                  value={feedback}
                  onChange={(event) => setFeedback(event.target.value)}
                />
                <div className="row">
                  <button
                    className="btn btn-primary btn-sm"
                    disabled={feedback.trim().length < 10 || Boolean(busy)}
                    onClick={() => {
                      onReview(post.id, "rejected", mode, feedback.trim());
                      setMode(null);
                      setFeedback("");
                    }}
                  >
                    Xác nhận từ chối
                  </button>
                  <button
                    className="btn btn-ghost btn-sm"
                    onClick={() => {
                      setMode(null);
                      setFeedback("");
                    }}
                  >
                    Huỷ
                  </button>
                </div>
              </div>
            ) : (
              <div className="post-actions">
                <button
                  className="btn btn-teal"
                  disabled={Boolean(busy)}
                  onClick={() => onReview(post.id, "approved")}
                >
                  ✓ Duyệt & lưu
                </button>
                <button
                  className="btn btn-sm"
                  disabled={Boolean(busy)}
                  onClick={() => setMode("quick_fix")}
                >
                  Sửa nhanh
                </button>
                <button
                  className="btn btn-sm"
                  disabled={Boolean(busy)}
                  onClick={() => setMode("replan")}
                >
                  Lên kế hoạch lại
                </button>
                {post.srtFile ? (
                  <a className="btn btn-ghost btn-sm" href={mediaUrl(projectId, post.srtFile)}>
                    Tải SRT
                  </a>
                ) : null}
              </div>
            )}
          </>
        ) : null}

        {post.status === "failed" ? (
          <div className="alert">
            <div style={{ flex: 1 }}>
              <strong>Video bị lỗi</strong>
              <div className="small" style={{ marginTop: 6 }}>
                Hệ thống chưa thể hoàn tất video này.
              </div>
              <details className="outline" style={{ marginTop: 8 }}>
                <summary>Chi tiết lỗi</summary>
                <div className="mono" style={{ whiteSpace: "pre-wrap", marginTop: 6 }}>
                  {post.error ?? "Không rõ nguyên nhân."}
                </div>
              </details>
            </div>
            <button className="btn btn-sm" onClick={() => onRetry(post.id)} disabled={Boolean(busy)}>
              Thử lại
            </button>
          </div>
        ) : null}

        {post.status === "approved" ? (
          <div className="alert success">
            <div style={{ flex: 1 }}>
              <strong>Đã lưu video</strong>
              Video, caption và phụ đề đã sẵn sàng. Bạn có thể tải video hoặc copy caption.
            </div>
            <div style={{ display: "grid", gap: 6 }}>
              <a
                className="btn btn-ghost btn-sm"
                href={acceptedUrl(post.acceptedDir ?? "", "video.mp4")}
                download
              >
                Tải video
              </a>
              <button className="btn btn-ghost btn-sm" onClick={() => onCopy(caption)}>
                Copy caption
              </button>
            </div>
          </div>
        ) : null}

        {post.status === "approved" || post.status === "rejected" ? (
          <div className="mono">
            {post.review?.decision === "rejected"
              ? `Bị từ chối (${post.review.mode === "quick_fix" ? "sửa nhanh" : "lên kế hoạch lại"}): ${
                  post.review.feedback
                }`
              : ""}
          </div>
        ) : null}

        {post.status !== "ready" && post.status !== "approved" ? (
          <details className="outline">
            <summary>Caption & dàn ý</summary>
            <div className="post-caption" style={{ marginTop: 10 }}>
              {post.variant.caption}
            </div>
            <div className="hashtags" style={{ marginTop: 8 }}>
              {post.variant.hashtags.map((tag) => (
                <span key={tag}>{tag.startsWith("#") ? tag : `#${tag}`}</span>
              ))}
            </div>
            <div className="plan-why" style={{ marginTop: 10 }}>
              {post.variant.angle}
            </div>
          </details>
        ) : null}
      </div>
    </article>
  );
}
