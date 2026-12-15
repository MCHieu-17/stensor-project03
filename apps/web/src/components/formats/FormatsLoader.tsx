"use client";

import { useEffect, useState } from "react";
import type { FormatDraft, FormatProfile } from "@contracts/types";
import { Notice } from "@/components/app/Notice";
import { Skeleton } from "@/components/ui/skeleton";
import { FormatsView, type SampleView, type VersionEntry } from "@/components/formats/FormatsView";
import type { RuleHealth, SignalView } from "@/components/formats/shared";
import { api, MARKETING } from "@/lib/api";

type Overview = {
  active: FormatProfile;
  versions: VersionEntry[];
  samples: SampleView[];
  drafts: FormatDraft[];
  signals?: SignalView[];
  health?: RuleHealth;
};

export function FormatsLoader() {
  const [data, setData] = useState<Overview | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api<Overview>(`${MARKETING}/formats`)
      .then(setData)
      .catch((caught) => setError(caught instanceof Error ? caught.message : String(caught)));
  }, []);

  if (error) return <Notice tone="danger">{error}</Notice>;
  if (!data) {
    return (
      <div className="grid gap-3" aria-busy="true" aria-label="Đang tải luật format">
        <Skeleton className="h-8 w-48" />
        <Skeleton className="h-10 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }
  return (
    <FormatsView
      initialActive={data.active}
      initialVersions={data.versions}
      initialSamples={data.samples}
      initialDrafts={data.drafts}
      initialSignals={data.signals}
      initialHealth={data.health}
    />
  );
}
