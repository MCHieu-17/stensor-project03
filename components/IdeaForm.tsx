"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import type { ResearchPolicy } from "@/lib/research/schema";

const SUGGESTIONS = [
  "Giải thích Reverse anything cho người mới",
  "World model là gì và vì sao ai cũng nói về nó",
  "OpenClaw hoạt động như thế nào",
];

export function IdeaForm({ researchAvailable = true }: { researchAvailable?: boolean }) {
  const router = useRouter();
  const [idea, setIdea] = useState("");
  const [researchPolicy, setResearchPolicy] = useState<ResearchPolicy>("auto");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (idea.trim().length < 6) {
      setError("Nhập một ý tưởng cụ thể hơn (ít nhất 6 ký tự).");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const res = await fetch("/api/projects", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          idea,
          researchPolicy: researchAvailable ? researchPolicy : "off",
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.error ?? "Không tạo được dự án.");
      router.push(`/p/${data.project.id}`);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
      setBusy(false);
    }
  }

  return (
    <form className="idea-form" onSubmit={submit}>
      <div className="field-label">
        <span>Ý tưởng video</span>
        <span>{idea.trim().length}/600</span>
      </div>
      <textarea
        className="input"
        placeholder="Ví dụ: Giải thích world model cho người không làm kỹ thuật, tập trung vào ví dụ đời thường…"
        value={idea}
        maxLength={600}
        onChange={(event) => setIdea(event.target.value)}
        disabled={busy}
      />
      <div className="chip-row">
        {SUGGESTIONS.map((suggestion) => (
          <button
            type="button"
            key={suggestion}
            className="chip"
            onClick={() => setIdea(suggestion)}
            disabled={busy}
          >
            {suggestion.split(" cho ")[0].split(" là gì")[0].split(" hoạt động")[0]}
          </button>
        ))}
      </div>
      {researchAvailable ? (
        <div className="research-choice">
          <div className="field-label">
            <span>Tìm thông tin web</span>
          </div>
          <select
            className="input"
            value={researchPolicy}
            onChange={(event) => setResearchPolicy(event.target.value as ResearchPolicy)}
            disabled={busy}
          >
            <option value="auto">Tự động — chỉ tìm khi chủ đề cần dữ liệu mới</option>
            <option value="always">Luôn tìm trước khi viết</option>
            <option value="off">Không tìm</option>
          </select>
          <span className="small muted">
            Hệ thống tự quyết định; bạn vẫn có thể ép tìm hoặc tắt hoàn toàn.
          </span>
        </div>
      ) : null}
      {error ? (
        <div className="alert" role="alert">
          <div>
            <strong>Chưa tạo được dự án</strong>
            {error}
          </div>
        </div>
      ) : null}
      <div className="row-between">
        <span className="small muted">Hệ thống sẽ đề xuất 3 hướng khác nhau</span>
        <button className="btn btn-primary" type="submit" disabled={busy}>
          {busy ? <span className="spinner" /> : null}
          {busy ? "Đang tạo dự án…" : "Tạo kế hoạch"}
        </button>
      </div>
    </form>
  );
}
