"use client";

import { useEffect, useState } from "react";
import type { FormatDraft, FormatProfile } from "@contracts/types";
import { FormatsView, type SampleView, type VersionEntry } from "@/components/formats/FormatsView";
import { api, MARKETING } from "@/lib/api";

type Overview = {
  active: FormatProfile;
  versions: VersionEntry[];
  samples: SampleView[];
  drafts: FormatDraft[];
};

export function FormatsLoader() {
  const [data, setData] = useState<Overview | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api<Overview>(`${MARKETING}/formats`)
      .then(setData)
      .catch((caught) => setError(caught instanceof Error ? caught.message : String(caught)));
  }, []);

  if (error) return <div className="alert">{error}</div>;
  if (!data) {
    return (
      <div className="card card-pad running">
        <span className="spinner" /> Đang tải luật format…
      </div>
    );
  }
  return (
    <FormatsView
      initialActive={data.active}
      initialVersions={data.versions}
      initialSamples={data.samples}
      initialDrafts={data.drafts}
    />
  );
}
