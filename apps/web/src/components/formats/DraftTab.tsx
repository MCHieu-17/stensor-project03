"use client";

import type { FormatDraft, FormatProfile } from "@contracts/types";
import { MetaList } from "@/components/app/MetaList";
import { Notice } from "@/components/app/Notice";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Textarea } from "@/components/ui/input";
import { Field } from "@/components/ui/field";
import { Spinner } from "@/components/ui/spinner";
import { Diff } from "./Diff";
import { FeedbackSignals } from "./FeedbackSignals";
import { when, type RuleHealth, type SampleView, type SignalView } from "./shared";

const DRAFT_STATUS: Record<FormatDraft["status"], { label: string; tone: "warn" | "info" | "danger" }> = {
  queued: { label: "Đang chờ hệ thống", tone: "info" },
  running: { label: "Hệ thống đang đọc mẫu", tone: "info" },
  ready: { label: "Chờ bạn", tone: "warn" },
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
  signals,
  health,
  onSuggest,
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
  signals: SignalView[];
  health: RuleHealth | null;
  onSuggest: () => void;
}) {
  if (!draft) {
    return (
      <div className="grid max-w-180 gap-5">
        <div>
          <h2 className="text-heading font-semibold">Đổi luật cho video mới</h2>
          <p className="mt-1 text-ui text-muted-foreground">
            Cho hệ thống biết bạn muốn đổi gì. Hệ thống đọc video mẫu và soạn bản nháp luật mới; bạn xem thay đổi rồi mới áp dụng.
          </p>
        </div>
        <Field label="Bạn muốn đổi gì?" counter={`${instruction.trim().length}/10 ký tự tối thiểu`}>
          {(p) => (
            <Textarea
              {...p}
              rows={4}
              value={instruction}
              onChange={(event) => setInstruction(event.target.value)}
              placeholder="Ví dụ: Nhịp nhanh hơn một chút, caption ngắn hơn, vẫn giữ 8 chương và kết bằng câu hỏi."
            />
          )}
        </Field>
        <fieldset className="grid gap-2">
          <legend className="mb-1 text-ui font-medium">Dùng video mẫu</legend>
          {readySamples.length === 0 ? (
            <p className="text-ui text-muted-foreground">
              Chưa có mẫu sẵn sàng.{" "}
              <Button variant="link" size="sm" className="h-auto p-0" onClick={goToSamples}>
                Thêm video mẫu
              </Button>
            </p>
          ) : (
            <div className="flex flex-wrap gap-2">
              {readySamples.map((sample) => (
                <label
                  key={sample.id}
                  className="flex cursor-pointer items-center gap-2 rounded-md border border-input bg-surface px-3 py-2 text-ui"
                >
                  <Checkbox
                    checked={selected.includes(sample.hash)}
                    onCheckedChange={(checked) =>
                      setSelected((current) =>
                        checked === true ? [...current, sample.hash] : current.filter((hash) => hash !== sample.hash),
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
            loading={busy === "draft"}
            disabled={Boolean(busy) || instruction.trim().length < 10 || selected.length === 0}
            onClick={onCreate}
          >
            Soạn luật mới
          </Button>
        </div>
        <FeedbackSignals signals={signals} health={health} busy={busy} onSuggest={onSuggest} />
      </div>
    );
  }

  const status = DRAFT_STATUS[draft.status];
  return (
    <div className="grid max-w-180 gap-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 className="text-heading font-semibold">Bản nháp {draft.id}</h2>
          <MetaList
            className="mt-1"
            items={[
              { label: "Tạo lúc", value: when(draft.createdAt) },
              { label: "Dựa trên", value: draft.baseVersion },
            ]}
          />
          {draft.instruction ? <p className="mt-2 text-content">“{draft.instruction}”</p> : null}
        </div>
        <Badge tone={status.tone}>{status.label}</Badge>
      </div>

      {draft.status === "queued" || draft.status === "running" ? (
        <p role="status" className="flex items-center gap-2 text-ui text-muted-foreground">
          <Spinner className="size-4 text-info" />
          Hệ thống đang đọc video mẫu và so sánh với luật hiện tại. Bạn có thể để tab này mở.
        </p>
      ) : null}

      {draft.status === "failed" ? (
        <Notice
          tone="danger"
          title="Không tạo được bản nháp"
          action={
            <Button size="sm" onClick={() => onDiscard(draft.id)} disabled={Boolean(busy)}>
              Xoá nháp
            </Button>
          }
        >
          {draft.error}
        </Notice>
      ) : null}

      {draft.proposed ? (
        <>
          <div>
            <h3 className="text-subheading font-semibold">Tóm tắt</h3>
            <p className="mt-1 text-content">{draft.proposed.summary}</p>
          </div>
          {draft.rationale ? (
            <div>
              <h3 className="text-subheading font-semibold">Vì sao hệ thống đề xuất như vậy</h3>
              <p className="mt-1 text-content">{draft.rationale}</p>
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
            <Button variant="primary" loading={busy === "publish"} disabled={Boolean(busy)} onClick={() => onPublish(draft.id)}>
              Áp dụng luật mới
            </Button>
            <Button disabled={Boolean(busy)} onClick={() => onDiscard(draft.id)}>
              Xoá nháp
            </Button>
          </div>
        </>
      ) : null}
    </div>
  );
}
