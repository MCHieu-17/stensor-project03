"use client";

import { ArrowRight, Loader2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import type { ResearchInput } from "@contracts/types";
import { Notice } from "@/components/app/Notice";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/input";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { api, MARKETING } from "@/lib/api";

type ResearchPolicy = NonNullable<ResearchInput["policy"]>;

const SUGGESTIONS = [
  { label: "Reverse anything", idea: "Giải thích Reverse anything cho người mới" },
  { label: "World model", idea: "World model là gì và vì sao ai cũng nói về nó" },
  { label: "OpenClaw", idea: "OpenClaw hoạt động như thế nào" },
];

const POLICIES: Array<{ value: ResearchPolicy; label: string; hint: string }> = [
  { value: "auto", label: "Tự động", hint: "Chỉ tìm khi chủ đề cần dữ liệu mới." },
  { value: "always", label: "Luôn tìm", hint: "Luôn tìm thông tin trên web trước khi viết." },
  { value: "off", label: "Không tìm", hint: "Viết từ kiến thức sẵn có, không tìm trên web." },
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
      const data = await api<{ project: { id: string } }>(`${MARKETING}/projects`, {
        body: { idea, researchPolicy: researchAvailable ? researchPolicy : "off" },
      });
      router.push(`/p/${data.project.id}`);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
      setBusy(false);
    }
  }

  const policy = POLICIES.find((item) => item.value === researchPolicy);

  return (
    <form className="grid gap-4" onSubmit={submit}>
      <div className="grid gap-1.5">
        <div className="flex items-baseline justify-between">
          <Label htmlFor="idea">Ý tưởng video</Label>
          <span className="text-xs text-muted-foreground">{idea.trim().length}/600</span>
        </div>
        <Textarea
          id="idea"
          placeholder="Ví dụ: Giải thích world model cho người không làm kỹ thuật, tập trung vào ví dụ đời thường…"
          value={idea}
          maxLength={600}
          onChange={(event) => setIdea(event.target.value)}
          disabled={busy}
        />
        <div className="flex flex-wrap items-center gap-2 pt-1">
          <span className="text-[13px] text-muted-foreground">Gợi ý:</span>
          {SUGGESTIONS.map((suggestion) => (
            <button
              type="button"
              key={suggestion.label}
              onClick={() => setIdea(suggestion.idea)}
              disabled={busy}
              className="rounded-full border border-input bg-surface px-3 py-1 text-[13px] font-semibold text-muted-foreground transition-colors hover:bg-muted hover:text-foreground disabled:opacity-50"
            >
              {suggestion.label}
            </button>
          ))}
        </div>
      </div>

      {researchAvailable ? (
        <div className="grid gap-1.5">
          <Label id="research-label">Tìm thông tin trên web</Label>
          <ToggleGroup
            type="single"
            aria-labelledby="research-label"
            value={researchPolicy}
            onValueChange={(value) => {
              if (value) setResearchPolicy(value as ResearchPolicy);
            }}
            disabled={busy}
            className="flex flex-wrap gap-2"
          >
            {POLICIES.map((item) => (
              <ToggleGroupItem key={item.value} value={item.value}>
                {item.label}
              </ToggleGroupItem>
            ))}
          </ToggleGroup>
          <p className="text-[13px] text-muted-foreground">{policy?.hint}</p>
        </div>
      ) : null}

      {error ? (
        <Notice tone="danger" title="Chưa tạo được dự án">
          {error}
        </Notice>
      ) : null}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <span className="text-[13px] text-muted-foreground">Hệ thống sẽ đề xuất 3 hướng khác nhau.</span>
        <Button variant="primary" size="lg" type="submit" disabled={busy}>
          {busy ? <Loader2 className="animate-spin" /> : null}
          {busy ? "Đang tạo dự án…" : "Tạo kế hoạch"}
          {busy ? null : <ArrowRight />}
        </Button>
      </div>
    </form>
  );
}
