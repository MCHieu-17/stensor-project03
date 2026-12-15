"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import type { ResearchInput } from "@contracts/types";
import { Notice } from "@/components/app/Notice";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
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
      <div className="grid gap-3">
        <Field label="Ý tưởng video" counter={`${idea.trim().length}/600`}>
          {(p) => (
            <Textarea
              {...p}
              rows={4}
              placeholder="Ví dụ: Giải thích world model cho người không làm kỹ thuật, tập trung vào ví dụ đời thường…"
              value={idea}
              maxLength={600}
              onChange={(event) => setIdea(event.target.value)}
              disabled={busy}
            />
          )}
        </Field>
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-meta text-muted-foreground">Gợi ý:</span>
          {SUGGESTIONS.map((suggestion) => (
            <Button type="button" size="sm" key={suggestion.label} onClick={() => setIdea(suggestion.idea)} disabled={busy}>
              {suggestion.label}
            </Button>
          ))}
        </div>
      </div>

      {error ? (
        <Notice tone="danger" title="Chưa tạo được dự án">
          {error}
        </Notice>
      ) : null}

      {/* Một hàng: lựa chọn bên trái, nút chính bên phải, cùng cao 36px và cùng căn giữa theo chiều dọc. */}
      <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 border-t border-border pt-4">
        {researchAvailable ? (
          <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
            <Label id="research-label">Tìm trên web</Label>
            <ToggleGroup
              type="single"
              aria-labelledby="research-label"
              value={researchPolicy}
              onValueChange={(value) => {
                if (value) setResearchPolicy(value as ResearchPolicy);
              }}
              disabled={busy}
            >
              {POLICIES.map((item) => (
                <ToggleGroupItem key={item.value} value={item.value}>
                  {item.label}
                </ToggleGroupItem>
              ))}
            </ToggleGroup>
          </div>
        ) : (
          <span />
        )}
        <Button variant="primary" type="submit" loading={busy}>
          {busy ? "Đang tạo dự án…" : "Tạo dự án"}
        </Button>
      </div>
      <p className="-mt-1 text-meta text-muted-foreground">
        {researchAvailable ? `${policy?.hint} ` : ""}Hệ thống sẽ viết 3 phương án khác nhau.
      </p>
    </form>
  );
}
