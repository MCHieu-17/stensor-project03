"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import type { VoiceSnapshot } from "@contracts/types";
import { EmptyState } from "@/components/app/EmptyState";
import { ProjectView } from "@/components/ProjectView";
import { Skeleton } from "@/components/ui/skeleton";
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
      <EmptyState title={error}>
        <Link href="/" className="font-semibold text-primary underline underline-offset-4">
          Về danh sách dự án
        </Link>
      </EmptyState>
    );
  }
  if (!state) {
    return (
      <div className="grid gap-3" aria-busy="true" aria-label="Đang tải dự án">
        <Skeleton className="h-8 w-2/3" />
        <Skeleton className="h-6 w-full" />
        <Skeleton className="h-48 w-full" />
      </div>
    );
  }
  return <ProjectView id={id} initial={state.project} settings={state.voice} />;
}
