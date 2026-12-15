"use client";

import { Loader2 } from "lucide-react";
import type { FormatDraft, FormatProfile } from "@contracts/types";
import { Notice } from "@/components/app/Notice";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Textarea } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Diff } from "./Diff";
import { when, type SampleView } from "./shared";

const DRAFT_STATUS: Record<FormatDraft["status"], { label: string; tone: "warn" | "info" | "danger" }> = {
  queued: { label: "Đang chờ trợ lý", tone: "info" },
  running: { label: "Trợ lý đang đọc mẫu", tone: "info" },
  ready: { label: "Chờ bạn duyệt", tone: "warn" },
  failed: { label: "Lỗi", tone: "danger" },
};

export function DraftTab({
  active,
  draft,
  readySamples,
  selected,
  setSelected,
  instruction,
  setInstruction,
  busy,
  onCreate,
  onPublish,
  onDiscard,
  goToSamples,
}: {
  active: FormatProfile;
  draft: FormatDraft | null;
  readySamples: SampleView[];
  selected: string[];
  setSelected: (update: (current: string[]) => string[]) => void;
  instruction: string;
  setInstruction: (value: string) => void;
  busy: string | null;
  onCreate: () => void;
  onPublish: (id: string) => void;
  onDiscard: (id: string) => void;
  goToSamples: () => void;
}) {
  if (!draft) {
    return (
      <Card>
        <CardContent className="grid gap-4">
          <div>
            <h2 className="text-base font-semibold">Đổi luật cho video mới</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              Nhắn cho trợ lý bạn muốn đổi gì. Trợ lý đọc video mẫu, soạn một bản nháp luật mới; bạn xem thay đổi rồi
              mới áp dụng.
            </p>
          </div>
          <div className="grid gap-1.5">
            <Label htmlFor="format-instruction">Bạn muốn đổi gì?</Label>
            <Textarea
              id="format-instruction"
              rows={4}
              value={instruction}
              onChange={(event) => setInstruction(event.target.value)}
              placeholder="Ví dụ: Nhịp nhanh hơn một chút, caption ngắn hơn, vẫn giữ 8 chương và kết bằng câu hỏi."
            />
            <p className="text-xs text-muted-foreground">Tối thiểu 10 ký tự ({instruction.trim().length}/10).</p>
          </div>
          <fieldset className="grid gap-2">
            <legend className="mb-1 text-sm font-semibold">Dùng video mẫu</legend>
            {readySamples.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                Chưa có mẫu sẵn sàng.{" "}
                <button type="button" className="font-semibold text-primary underline underline-offset-4" onClick={goToSamples}>
                  Thêm video mẫu
                </button>
              </p>
            ) : (
              <div className="flex flex-wrap gap-2">
                {readySamples.map((sample) => (
                  <label
                    key={sample.id}
                    className="flex cursor-pointer items-center gap-2 rounded-md border border-input bg-surface px-3 py-2 text-sm"
                  >
                    <Checkbox
                      checked={selected.includes(sample.hash)}
                      onCheckedChange={(checked) =>
                        setSelected((current) =>
                          checked === true
                            ? [...current, sample.hash]
                            : current.filter((hash) => hash !== sample.hash),
                        )
                      }
                    />
                    {sample.fileName}
                  </label>
                ))}
              </div>
            )}
          </fieldset>
          <div>
            <Button
              variant="primary"
              disabled={Boolean(busy) || instruction.trim().length < 10 || selected.length === 0}
              onClick={onCreate}
            >
              {busy === "draft" ? <Loader2 className="animate-spin" /> : null}
              {busy === "draft" ? "Đang gửi…" : "Nhờ trợ lý soạn luật mới"}
            </Button>
          </div>
        </CardContent>
      </Card>
    );
  }

  const status = DRAFT_STATUS[draft.status];
  return (
    <Card>
      <CardContent className="grid gap-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold">Bản nháp {draft.id}</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              {when(draft.createdAt)} · dựa trên {draft.baseVersion}
            </p>
            {draft.instruction ? <p className="mt-2 text-sm">“{draft.instruction}”</p> : null}
          </div>
          <Badge tone={status.tone}>{status.label}</Badge>
        </div>

        {draft.status === "queued" || draft.status === "running" ? (
          <p className="flex items-center gap-2 text-sm text-muted-foreground">
            <Loader2 className="size-4 animate-spin" />
            Trợ lý đang đọc video mẫu và so sánh với luật hiện tại. Bạn có thể để tab này mở.
          </p>
        ) : null}

        {draft.status === "failed" ? (
          <Notice
            tone="danger"
            title="Trợ lý không tạo được bản nháp"
            action={
              <Button size="sm" onClick={() => onDiscard(draft.id)} disabled={Boolean(busy)}>
                Huỷ nháp
              </Button>
            }
          >
            {draft.error}
          </Notice>
        ) : null}

        {draft.proposed ? (
          <>
            <div>
              <h3 className="text-sm font-semibold">Tóm tắt</h3>
              <p className="mt-1 text-sm">{draft.proposed.summary}</p>
            </div>
            {draft.rationale ? (
              <div>
                <h3 className="text-sm font-semibold">Vì sao trợ lý chọn như vậy</h3>
                <p className="mt-1 text-sm">{draft.rationale}</p>
              </div>
            ) : null}
            <Diff before={active} after={draft.proposed} />
            {draft.warnings?.length ? (
              <Notice tone="warn" title="Lưu ý">
                <ul className="mt-1 list-disc pl-5">
                  {draft.warnings.map((warning) => (
                    <li key={warning}>{warning}</li>
                  ))}
                </ul>
              </Notice>
            ) : null}
            <div className="flex flex-wrap gap-2">
              <Button variant="primary" disabled={Boolean(busy)} onClick={() => onPublish(draft.id)}>
                {busy === "publish" ? <Loader2 className="animate-spin" /> : null}
                {busy === "publish" ? "Đang áp dụng…" : "Áp dụng luật mới"}
              </Button>
              <Button disabled={Boolean(busy)} onClick={() => onDiscard(draft.id)}>
                Huỷ nháp
              </Button>
            </div>
          </>
        ) : null}
      </CardContent>
    </Card>
  );
}
