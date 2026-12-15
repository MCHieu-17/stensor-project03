"use client";

import { useEffect, useMemo, useState } from "react";
import { toast } from "sonner";
import type { FormatDraft, FormatProfile } from "@contracts/types";
import { ConfirmDialog, type ConfirmRequest } from "@/components/app/ConfirmDialog";
import { Notice } from "@/components/app/Notice";
import { PageContainer } from "@/components/app/PageContainer";
import { PageHeader } from "@/components/app/PageHeader";
import { Button } from "@/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api, MARKETING } from "@/lib/api";
import { ActiveRules } from "./ActiveRules";
import { DraftTab } from "./DraftTab";
import { HistoryTab } from "./HistoryTab";
import { SamplesTab } from "./SamplesTab";
import type { RuleHealth, SampleView, SignalView, VersionEntry } from "./shared";

export type { SampleView, VersionEntry } from "./shared";

type Props = {
  initialActive: FormatProfile;
  initialVersions: VersionEntry[];
  initialSamples: SampleView[];
  initialDrafts: FormatDraft[];
  initialSignals?: SignalView[];
  initialHealth?: RuleHealth | null;
};

type TabKey = "rules" | "samples" | "draft" | "history";

export function FormatsView({
  initialActive,
  initialVersions,
  initialSamples,
  initialDrafts,
  initialSignals = [],
  initialHealth = null,
}: Props) {
  const [active, setActive] = useState(initialActive);
  const [versions, setVersions] = useState(initialVersions);
  const [samples, setSamples] = useState(initialSamples);
  const [drafts, setDrafts] = useState(initialDrafts);
  const [signals, setSignals] = useState(initialSignals);
  const [health, setHealth] = useState(initialHealth);
  const [selected, setSelected] = useState<string[]>(
    initialSamples.filter((sample) => sample.status === "ready").map((sample) => sample.hash),
  );
  const [instruction, setInstruction] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<TabKey>("rules");
  const [confirm, setConfirm] = useState<ConfirmRequest | null>(null);

  const draft = drafts[0] ?? null;
  const waiting =
    samples.some((sample) => sample.status === "queued" || sample.status === "processing") ||
    draft?.status === "queued" ||
    draft?.status === "running";

  const readySamples = useMemo(() => samples.filter((sample) => sample.status === "ready"), [samples]);

  async function refresh() {
    const data = await api<{
      active: FormatProfile;
      versions: VersionEntry[];
      samples: SampleView[];
      drafts: FormatDraft[];
      signals?: SignalView[];
      health?: RuleHealth;
    }>(`${MARKETING}/formats`);
    setSignals(data.signals ?? []);
    setHealth(data.health ?? null);
    setActive(data.active);
    setVersions(data.versions);
    setSamples(data.samples);
    setDrafts(data.drafts);
    setSelected((current) => {
      const ready = new Set<string>(
        data.samples.filter((sample) => sample.status === "ready").map((sample) => sample.hash),
      );
      const kept = current.filter((hash) => ready.has(hash));
      return kept.length ? kept : [...ready];
    });
  }

  useEffect(() => {
    if (!waiting) return;
    const timer = setInterval(() => {
      void refresh().catch((cause) => setError(cause instanceof Error ? cause.message : String(cause)));
    }, 2500);
    return () => clearInterval(timer);
  }, [waiting]);

  async function run(action: string, fn: () => Promise<void>) {
    setBusy(action);
    setError(null);
    try {
      await fn();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : String(cause));
    } finally {
      setBusy(null);
    }
  }

  async function upload(file: File) {
    await run("upload", async () => {
      await api(`${MARKETING}/formats/samples`, {
        raw: file,
        headers: {
          "Content-Type": "application/octet-stream",
          "x-filename": encodeURIComponent(file.name),
        },
      });
      await refresh();
      toast.success("Đã thêm video mẫu. Hệ thống đang đọc video.");
    });
  }

  async function scan() {
    await run("scan", async () => {
      await api(`${MARKETING}/formats/samples/scan`, { method: "POST" });
      await refresh();
      toast.success("Đã quét thư mục video mẫu.");
    });
  }

  async function retrySample(id: string) {
    await run(`retry-${id}`, async () => {
      await api(`${MARKETING}/formats/samples/${id}/retry`, { method: "POST" });
      await refresh();
    });
  }

  function removeSample(sample: SampleView, removeFile: boolean) {
    setConfirm({
      title: removeFile ? "Xoá video mẫu và tệp?" : "Bỏ video mẫu khỏi thư viện?",
      description: removeFile
        ? `Xoá "${sample.fileName}" khỏi thư viện và xoá luôn tệp trên máy chủ. Không thể hoàn tác.`
        : `Bỏ "${sample.fileName}" khỏi thư viện. Tệp trên máy chủ vẫn được giữ.`,
      confirmLabel: removeFile ? "Xoá cả tệp" : "Bỏ khỏi thư viện",
      cancelLabel: "Giữ lại",
      destructive: removeFile,
      onConfirm: () =>
        run(`delete-${sample.id}`, async () => {
          await api(`${MARKETING}/formats/samples/${sample.id}${removeFile ? "" : "?keepFile=1"}`, {
            method: "DELETE",
          });
          await refresh();
        }),
    });
  }

  async function createDraft() {
    await run("draft", async () => {
      await api(`${MARKETING}/formats/drafts`, { body: { instruction, sampleHashes: selected } });
      toast.success("Hệ thống đang đọc mẫu và soạn luật mới.");
      await refresh();
    });
  }

  async function suggestFromFeedback() {
    await run("suggest", async () => {
      await api(`${MARKETING}/formats/drafts/from-feedback`, { method: "POST" });
      toast.success("Hệ thống đang đọc góp ý của bạn và soạn luật mới.");
      await refresh();
    });
  }

  function publish(id: string) {
    setConfirm({
      title: "Áp dụng luật mới?",
      description: "Luật này áp dụng cho các video mới. Video cũ vẫn giữ luật cũ.",
      confirmLabel: "Áp dụng luật mới",
      cancelLabel: "Chưa áp dụng",
      onConfirm: () =>
        run("publish", async () => {
          const data = await api<{ id: string }>(`${MARKETING}/formats/drafts/${id}/publish`, { method: "POST" });
          toast.success(`Đã áp dụng luật ${data.id}. Video mới sẽ dùng luật này.`);
          await refresh();
          setInstruction("");
          setTab("rules");
        }),
    });
  }

  function discard(id: string) {
    setConfirm({
      title: "Xoá bản nháp này?",
      description: "Bản nháp sẽ bị xoá. Luật đang dùng không thay đổi.",
      confirmLabel: "Xoá nháp",
      cancelLabel: "Giữ nháp",
      destructive: true,
      onConfirm: () =>
        run("discard", async () => {
          await api(`${MARKETING}/formats/drafts/${id}`, { method: "DELETE" });
          await refresh();
        }),
    });
  }

  return (
    <PageContainer className="grid gap-6 [&>*]:min-w-0">
      <PageHeader
        title="Mẫu & luật"
        description="Luật giữ một phong cách chung cho mọi video: số chương, nhịp, giọng văn, màu sắc. Thêm video mẫu, nói bạn muốn đổi gì, xem thay đổi rồi mới áp dụng."
      />

      {error ? (
        <Notice
          tone="danger"
          action={
            <Button variant="link" size="sm" onClick={() => setError(null)}>
              Đóng
            </Button>
          }
        >
          {error}
        </Notice>
      ) : null}

      {draft?.status === "ready" && tab !== "draft" ? (
        <Notice
          tone="warn"
          title="Có bản nháp luật mới đang chờ bạn duyệt"
          action={
            <Button size="sm" onClick={() => setTab("draft")}>
              Xem bản nháp
            </Button>
          }
        />
      ) : null}

      <Tabs value={tab} onValueChange={(value) => setTab(value as TabKey)}>
        <TabsList aria-label="Mục của Mẫu & luật">
          <TabsTrigger value="rules">Luật đang dùng</TabsTrigger>
          <TabsTrigger value="samples">
            Video mẫu
            <span className="ml-1.5 text-meta font-normal tabular-nums text-muted-foreground">{samples.length}</span>
          </TabsTrigger>
          <TabsTrigger value="draft">
            Đổi luật
            {draft ? <span className="ml-1.5 inline-block size-1.5 rounded-full bg-warn" role="img" aria-label="Có bản nháp" /> : null}
          </TabsTrigger>
          <TabsTrigger value="history">Lịch sử</TabsTrigger>
        </TabsList>

        <TabsContent value="rules">
          <ActiveRules active={active} />
        </TabsContent>
        <TabsContent value="samples">
          <SamplesTab
            samples={samples}
            busy={busy}
            onUpload={(file) => void upload(file)}
            onScan={() => void scan()}
            onRetry={(id) => void retrySample(id)}
            onRemove={removeSample}
          />
        </TabsContent>
        <TabsContent value="draft">
          <DraftTab
            active={active}
            draft={draft}
            readySamples={readySamples}
            selected={selected}
            setSelected={(update) => setSelected(update)}
            instruction={instruction}
            setInstruction={setInstruction}
            busy={busy}
            onCreate={() => void createDraft()}
            onPublish={publish}
            onDiscard={discard}
            goToSamples={() => setTab("samples")}
            signals={signals}
            health={health}
            onSuggest={() => void suggestFromFeedback()}
          />
        </TabsContent>
        <TabsContent value="history">
          <HistoryTab versions={versions} />
        </TabsContent>
      </Tabs>

      <ConfirmDialog request={confirm} onClose={() => setConfirm(null)} />
    </PageContainer>
  );
}
