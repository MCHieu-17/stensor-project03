import Link from "next/link";
import { DeleteProjectButton } from "@/components/DeleteProjectButton";
import { IdeaForm } from "@/components/IdeaForm";
import { SiteHeader } from "@/components/SiteHeader";
import { STAGE_LABEL } from "@/core/labels";
import { isSearchConfigured } from "@/research/search";
import { listProjects } from "@/core/store";
import { isPostPending, type ProjectStage } from "@/core/types";

export const dynamic = "force-dynamic";

const TONE: Record<ProjectStage, string> = {
  planning: "blue",
  plan_review: "yellow",
  producing: "coral",
  final_review: "yellow",
  done: "teal",
};

function when(iso: string): string {
  const date = new Date(iso);
  const diff = Date.now() - date.getTime();
  const minutes = Math.round(diff / 60000);
  if (minutes < 1) return "vừa xong";
  if (minutes < 60) return `${minutes} phút trước`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} giờ trước`;
  return new Intl.DateTimeFormat("vi-VN", { day: "2-digit", month: "2-digit" }).format(date);
}

export default async function HomePage() {
  const projects = await listProjects();

  return (
    <div className="shell">
      <SiteHeader />

      <section className="hero hero-grid">
        <div>
          <span className="hero-badge">Ý tưởng → Kịch bản → Video</span>
          <h1 style={{ marginTop: 18 }}>
            Một ý tưởng.
            <br />
            Ba hướng kể.
            <br />
            Một video dọc.
          </h1>
          <p className="lede">
            Nhập ý tưởng, nhận ba hướng kể. Chọn hướng bạn thích, hệ thống viết lời, thu giọng đọc
            và dựng video dọc hoàn chỉnh — sẵn sàng để duyệt và đăng.
          </p>
          <div style={{ display: "flex", gap: 8, marginTop: 22, flexWrap: "wrap" }}>
            <span className="badge">Video dọc 9:16</span>
            <span className="badge">Phụ đề tự động</span>
            <span className="badge">Giọng đọc tiếng Việt</span>
          </div>
        </div>

        <div className="card card-pad">
          <IdeaForm researchAvailable={isSearchConfigured()} />
        </div>
      </section>

      <section>
        <div className="section-head">
          <div>
            <h2>Dự án</h2>
            <p className="lede" style={{ marginTop: 4 }}>
              Mỗi dự án đi qua 5 bước: lên kế hoạch, duyệt kế hoạch, sản xuất, duyệt video, lưu.
            </p>
          </div>
          <span className="mono">{projects.length} dự án</span>
        </div>

        {projects.length === 0 ? (
          <div className="card empty">
            Chưa có dự án nào. Nhập một ý tưởng ở trên để bắt đầu.
          </div>
        ) : (
          <div className="project-grid">
            {projects.map((project) => {
              const active = project.attempts.find((a) => a.id === project.activeAttemptId);
              const cover = project.posts.find((p) => p.posterFile);
              const approved = project.posts.filter((p) => p.status === "approved").length;
              const running =
                project.attempts.some((a) => a.status === "pending" || a.status === "running") ||
                project.posts.some(isPostPending);
              return (
                <div key={project.id} className="card project-card">
                  <Link href={`/p/${project.id}`} className="project-card-link">
                    <div className="project-cover">
                      {cover?.posterFile ? (
                        // eslint-disable-next-line @next/next/no-img-element
                        <img
                          src={`/api/media?p=${encodeURIComponent(project.id)}/${cover.posterFile
                            .split("/")
                            .map(encodeURIComponent)
                            .join("/")}`}
                          alt=""
                        />
                      ) : (
                        <span className="placeholder">Chưa có video</span>
                      )}
                    </div>
                    <div className="project-body">
                      <div className="project-meta">
                        <span className={`badge ${TONE[project.stage]}`}>
                          {STAGE_LABEL[project.stage]}
                        </span>
                        <span className="mono">{when(project.updatedAt)}</span>
                      </div>
                      <div className="project-title">{project.idea}</div>
                      <div className="project-meta">
                        <span className="mono">{active?.variants.length ?? 0} phương án</span>
                        <span className="mono">·</span>
                        <span className="mono">{project.posts.length} video</span>
                        {approved > 0 ? (
                          <>
                            <span className="mono">·</span>
                            <span className="mono" style={{ color: "var(--teal)" }}>
                              {approved} đã duyệt
                            </span>
                          </>
                        ) : null}
                      </div>
                    </div>
                  </Link>
                  <DeleteProjectButton
                    projectId={project.id}
                    idea={project.idea}
                    disabled={running}
                    disabledReason="Không thể xoá khi dự án đang chạy"
                  />
                </div>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
