"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import type { VoiceSnapshot } from "@contracts/types";
import { ProjectView } from "@/components/ProjectView";
import { api, ApiError, MARKETING } from "@/lib/api";
import type { Project } from "@/lib/types";

/** Loads the first snapshot; ProjectView then polls on its own. */
export function ProjectLoader({ id }: { id: string }) {
  const [state, setState] = useState<{ project: Project; voice: VoiceSnapshot } | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([
      api<{ project: Project }>(`${MARKETING}/projects/${id}`),
      api<{ settings: { tts: VoiceSnapshot } }>(`${MARKETING}/voices`),
    ])
      .then(([p, v]) => setState({ project: p.project, voice: v.settings.tts }))
      .catch((caught) =>
        setError(
          caught instanceof ApiError && caught.status === 404
            ? "Không tìm thấy dự án này."
            : caught instanceof Error
              ? caught.message
              : String(caught),
        ),
      );
  }, [id]);

  if (error) {
    return (
      <div className="card empty">
        {error} <Link href="/">Về danh sách dự án</Link>
      </div>
    );
  }
  if (!state) {
    return (
      <div className="card card-pad running">
        <span className="spinner" /> Đang tải dự án…
      </div>
    );
  }
  return <ProjectView id={id} initial={state.project} settings={state.voice} />;
}
