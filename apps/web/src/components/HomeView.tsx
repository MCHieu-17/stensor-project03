"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { DeleteProjectButton } from "@/components/DeleteProjectButton";
import { IdeaForm } from "@/components/IdeaForm";
import { api, MARKETING } from "@/lib/api";
import { STAGE_LABEL } from "@/lib/labels";
import type { ProjectStage } from "@/lib/types";

type Summary = {
  id: string;
  idea: string;
  stage: ProjectStage;
  updatedAt: string;
  variants: number;
  posts: number;
  approved: number;
  coverUrl: string | null;
  running: boolean;
};

const TONE: Record<ProjectStage, string> = {
  planning: "blue",
  plan_review: "yellow",
  producing: "coral",
  final_review: "yellow",
  done: "teal",
};

function when(iso: string): string {
  const date = new Date(iso);
  const minutes = Math.round((Date.now() - date.getTime()) / 60000);
  if (minutes < 1) return "vừa xong";
  if (minutes < 60) return `${minutes} phút trước`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} giờ trước`;
  return new Intl.DateTimeFormat("vi-VN", { day: "2-digit", month: "2-digit" }).format(date);
}

export function HomeView() {
  const [projects, setProjects] = useState<Summary[] | null>(null);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const data = await api<{ projects: Summary[] }>(`${MARKETING}/projects`);
      setProjects(data.projects);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
    }
  }, []);

  useEffect(() => {
    void load();
    const timer = setInterval(load, 4000);
    return () => clearInterval(timer);
  }, [load]);

  return (
    <>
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
          <IdeaForm researchAvailable />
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
          <span className="mono">{projects?.length ?? 0} dự án</span>
        </div>

        {error ? <div className="alert">{error}</div> : null}

        {projects === null ? (
          <div className="card card-pad running">
            <span className="spinner" /> Đang tải dự án…
          </div>
        ) : projects.length === 0 ? (
          <div className="card empty">Chưa có dự án nào. Nhập một ý tưởng ở trên để bắt đầu.</div>
        ) : (
          <div className="project-grid">
            {projects.map((project) => (
              <div key={project.id} className="card project-card">
                <Link href={`/p/${project.id}`} className="project-card-link">
                  <div className="project-cover">
                    {project.coverUrl ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img src={project.coverUrl} alt="" />
                    ) : (
                      <span className="placeholder">Chưa có video</span>
                    )}
                  </div>
                  <div className="project-body">
                    <div className="project-meta">
                      <span className={`badge ${TONE[project.stage]}`}>{STAGE_LABEL[project.stage]}</span>
                      <span className="mono">{when(project.updatedAt)}</span>
                    </div>
                    <div className="project-title">{project.idea}</div>
                    <div className="project-meta">
                      <span className="mono">{project.variants} phương án</span>
                      <span className="mono">·</span>
                      <span className="mono">{project.posts} video</span>
                      {project.approved > 0 ? (
                        <>
                          <span className="mono">·</span>
                          <span className="mono" style={{ color: "var(--teal)" }}>
                            {project.approved} đã duyệt
                          </span>
                        </>
                      ) : null}
                    </div>
                  </div>
                </Link>
                <DeleteProjectButton
                  projectId={project.id}
                  idea={project.idea}
                  disabled={project.stage === "planning" || project.stage === "producing"}
                  disabledReason="Không thể xoá khi dự án đang chạy"
                  onDeleted={load}
                />
              </div>
            ))}
          </div>
        )}
      </section>
    </>
  );
}
