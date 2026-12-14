"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import type { FormatDraft, FormatProfile, SampleRecord } from "@/format/schema";
import type { FormatIndex } from "@/format/schema";

type VersionEntry = FormatIndex["versions"][number];

type Props = {
  initialActive: FormatProfile;
  initialVersions: VersionEntry[];
  initialSamples: SampleRecord[];
  initialDrafts: FormatDraft[];
};

const STATUS_LABEL: Record<SampleRecord["status"], string> = {
  queued: "Chờ đọc",
  processing: "Đang đọc",
  ready: "Sẵn sàng",
  failed: "Lỗi",
};

function formatSeconds(value: number): string {
  const seconds = Math.max(0, Math.round(value));
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}

function when(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return new Intl.DateTimeFormat("vi-VN", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

function Swatches({ palette }: { palette: Record<string, string> }) {
  return (
    <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
      {Object.entries(palette).map(([name, color]) => (
        <span
          key={name}
          title={`${name}: ${color}`}
          style={{
            width: 26,
            height: 26,
            borderRadius: 8,
            background: color,
            border: "2px solid var(--navy)",
          }}
        />
      ))}
    </div>
  );
}

const LIMIT_LABELS: Array<[keyof FormatProfile["limits"], string]> = [
  ["chapters", "Số chương"],
  ["narrationWordsMin", "Từ tối thiểu/chương"],
  ["narrationWordsMax", "Từ tối đa/chương"],
  ["narrationWordsTotalMin", "Tổng từ tối thiểu"],
  ["narrationWordsTotalMax", "Tổng từ tối đa"],
  ["captionCharsMax", "Ký tự caption tối đa"],
  ["postCaptionWordsMax", "Từ caption đăng bài"],
  ["durationSecMin", "Thời lượng tối thiểu (s)"],
  ["durationSecMax", "Thời lượng tối đa (s)"],
  ["chapterLabelMax", "Ký tự nhãn chương"],
  ["sourceCharsMax", "Ký tự credit nguồn"],
];

function Diff({ before, after }: { before: FormatProfile; after: FormatProfile }) {
  const changedLimits = LIMIT_LABELS.filter(
    ([key]) => before.limits[key] !== after.limits[key],
  );
  return (
    <div style={{ display: "grid", gap: 18 }}>
      {changedLimits.length ? (
        <div>
          <strong>Giới hạn thay đổi</strong>
          <div className="table-wrap" style={{ marginTop: 8 }}>
            <table>
              <thead>
                <tr>
                  <th>Mục</th>
                  <th>Hiện tại</th>
                  <th>Luật mới</th>
                </tr>
              </thead>
              <tbody>
                {changedLimits.map(([key, label]) => (
                  <tr key={key}>
                    <td>{label}</td>
                    <td className="mono">{String(before.limits[key])}</td>
                    <td className="mono" style={{ color: "var(--coral)" }}>
                      {String(after.limits[key])}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <p className="mono">Không đổi giới hạn số chương/từ/ký tự.</p>
      )}

      <div>
        <strong>Cấu trúc kể chuyện</strong>
        <ol style={{ margin: "8px 0 0 20px", padding: 0 }}>
          {after.structure.map((beat, index) => {
            const old = before.structure[index];
            const changed =
              !old || old.label !== beat.label || old.goal !== beat.goal;
            return (
              <li key={beat.key} style={{ marginBottom: 6, color: changed ? "var(--coral)" : undefined }}>
                <strong>{beat.label}</strong> — {beat.goal}
              </li>
            );
          })}
        </ol>
      </div>

      <div style={{ display: "grid", gap: 12, gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))" }}>
        <div>
          <strong>Màu hiện tại</strong>
          <div style={{ marginTop: 8 }}>
            <Swatches palette={before.palette} />
          </div>
        </div>
        <div>
          <strong>Màu luật mới</strong>
          <div style={{ marginTop: 8 }}>
            <Swatches palette={after.palette} />
          </div>
        </div>
      </div>

      <div>
        <strong>Nhịp hình ảnh</strong>
        <p className="mono" style={{ marginTop: 6 }}>
          Mở bài: {after.visual.layoutPolicy.first.join(", ")} · Kết bài:{" "}
          {after.visual.layoutPolicy.last.join(", ")} · Tối thiểu{" "}
          {after.visual.layoutPolicy.minDistinct} layout
        </p>
      </div>

      <details>
        <summary>Luật ngôn ngữ mới</summary>
        <p style={{ marginTop: 8 }}>{after.language.tone}</p>
        <ul style={{ margin: "8px 0 0 20px", padding: 0 }}>
          {after.language.rules.map((rule) => (
            <li key={rule}>{rule}</li>
          ))}
        </ul>
      </details>
    </div>
  );
}

export function FormatsView({
  initialActive,
  initialVersions,
  initialSamples,
  initialDrafts,
}: Props) {
  const [active, setActive] = useState(initialActive);
  const [versions, setVersions] = useState(initialVersions);
  const [samples, setSamples] = useState(initialSamples);
  const [drafts, setDrafts] = useState(initialDrafts);
  const [selected, setSelected] = useState<string[]>(
    initialSamples.filter((sample) => sample.status === "ready").map((sample) => sample.hash),
  );
  const [instruction, setInstruction] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const draft = drafts[0] ?? null;
  const waiting =
    samples.some((sample) => sample.status === "queued" || sample.status === "processing") ||
    draft?.status === "queued" ||
    draft?.status === "running";

  const readySamples = useMemo(
    () => samples.filter((sample) => sample.status === "ready"),
    [samples],
  );

  async function refresh() {
    const response = await fetch("/api/formats", { cache: "no-store" });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error ?? "Không tải được dữ liệu.");
    setActive(data.active);
    setVersions(data.versions);
    setSamples(data.samples);
    setDrafts(data.drafts);
    setSelected((current) => {
      const ready = new Set<string>(
        (data.samples as SampleRecord[])
          .filter((sample) => sample.status === "ready")
          .map((sample) => sample.hash),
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
    setNotice(null);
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
      const response = await fetch("/api/formats/samples", {
        method: "POST",
        headers: {
          "Content-Type": "application/octet-stream",
          "x-filename": encodeURIComponent(file.name),
        },
        body: file,
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error ?? "Tải video thất bại.");
      await refresh();
      setNotice("Đã thêm video mẫu. Hệ thống đang đọc video.");
    });
  }

  async function scan() {
    await run("scan", async () => {
      const response = await fetch("/api/formats/samples/scan", { method: "POST" });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error ?? "Không quét được thư mục videos.");
      await refresh();
      setNotice("Đã quét thư mục videos/.");
    });
  }

  async function retrySample(id: string) {
    await run(`retry-${id}`, async () => {
      const response = await fetch(`/api/formats/samples/${id}/retry`, { method: "POST" });
      if (!response.ok) throw new Error((await response.json()).error ?? "Không thử lại được.");
      await refresh();
    });
  }

  async function removeSample(sample: SampleRecord, removeFile: boolean) {
    if (
      !window.confirm(
        removeFile
          ? `Xoá "${sample.fileName}" khỏi thư viện và xoá luôn tệp trong videos/?`
          : `Bỏ "${sample.fileName}" khỏi thư viện? Tệp trong videos/ vẫn được giữ.`,
      )
    ) {
      return;
    }
    await run(`delete-${sample.id}`, async () => {
      const response = await fetch(
        `/api/formats/samples/${sample.id}${removeFile ? "?file=1" : ""}`,
        { method: "DELETE" },
      );
      if (!response.ok) throw new Error((await response.json()).error ?? "Không xoá được.");
      await refresh();
    });
  }

  async function createDraft() {
    await run("draft", async () => {
      const response = await fetch("/api/formats/drafts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ instruction, sampleHashes: selected }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error ?? "Không tạo được bản nháp.");
      setNotice("Trợ lý đang đọc mẫu và soạn luật mới.");
      await refresh();
    });
  }

  async function publish(id: string) {
    if (!window.confirm("Áp dụng luật này cho các video mới? Video cũ vẫn giữ luật cũ.")) return;
    await run("publish", async () => {
      const response = await fetch(`/api/formats/drafts/${id}/publish`, { method: "POST" });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error ?? "Không áp dụng được.");
      setNotice(`Đã áp dụng luật ${data.id}. Video mới sẽ dùng luật này.`);
      await refresh();
    });
  }

  async function discard(id: string) {
    if (!window.confirm("Huỷ bản nháp này?")) return;
    await run("discard", async () => {
      const response = await fetch(`/api/formats/drafts/${id}`, { method: "DELETE" });
      if (!response.ok) throw new Error((await response.json()).error ?? "Không huỷ được.");
      await refresh();
    });
  }

  return (
    <div style={{ display: "grid", gap: 24 }}>
      <section>
        <span className="hero-badge">Mẫu & luật</span>
        <h1 style={{ marginTop: 14 }}>Giữ một “chất” cho mọi video.</h1>
        <p className="lede">
          Đưa video mẫu vào đây. Khi bạn muốn đổi nhịp, cấu trúc hay màu sắc, nhắn cho trợ lý.
          Trợ lý sẽ đề xuất luật mới, bạn xem thay đổi rồi mới áp dụng.
        </p>
      </section>

      {error ? (
        <div className="alert">
          <div>{error}</div>
        </div>
      ) : null}
      {notice ? (
        <div className="alert info">
          <div>{notice}</div>
        </div>
      ) : null}

      <section className="card card-pad">
        <div className="section-head">
          <div>
            <h2>Video mẫu</h2>
            <p className="lede" style={{ marginTop: 4 }}>
              Video trong thư mục <span className="mono">videos/</span> hoặc tải lên tại đây.
              Mẫu được đọc trên máy; một vài khung hình được gửi tới dịch vụ AI để đọc bố cục.
            </p>
          </div>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <input
              ref={fileRef}
              type="file"
              accept="video/mp4,video/quicktime,video/webm"
              hidden
              onChange={(event) => {
                const file = event.target.files?.[0];
                event.target.value = "";
                if (file) void upload(file);
              }}
            />
            <button
              className="btn btn-primary"
              disabled={Boolean(busy)}
              onClick={() => fileRef.current?.click()}
            >
              {busy === "upload" ? "Đang tải lên…" : "Thêm video mẫu"}
            </button>
            <button className="btn" disabled={Boolean(busy)} onClick={() => void scan()}>
              {busy === "scan" ? "Đang quét…" : "Quét thư mục videos"}
            </button>
          </div>
        </div>

        {samples.length === 0 ? (
          <div className="empty" style={{ marginTop: 16 }}>
            Chưa có video mẫu. Thêm một video dọc 9:16 để bắt đầu.
          </div>
        ) : (
          <div
            style={{
              display: "grid",
              gap: 14,
              gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))",
              marginTop: 16,
            }}
          >
            {samples.map((sample) => {
              const analysis = sample.analysis;
              return (
                <div key={sample.id} className="card" style={{ overflow: "hidden" }}>
                  <div style={{ aspectRatio: "9 / 16", background: "var(--cream)", maxHeight: 260 }}>
                    {sample.status === "ready" ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={`/api/formats/samples/${sample.id}/frame/1`}
                        alt=""
                        style={{ width: "100%", height: "100%", objectFit: "cover" }}
                      />
                    ) : (
                      <div className="empty" style={{ height: "100%" }}>
                        {STATUS_LABEL[sample.status]}
                      </div>
                    )}
                  </div>
                  <div style={{ padding: 14, display: "grid", gap: 8 }}>
                    <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                      <strong style={{ overflow: "hidden", textOverflow: "ellipsis" }}>
                        {sample.fileName}
                      </strong>
                      <span className={`badge ${sample.status === "ready" ? "teal" : sample.status === "failed" ? "red" : "yellow"}`}>
                        {STATUS_LABEL[sample.status]}
                      </span>
                    </div>
                    {analysis ? (
                      <div className="mono" style={{ fontSize: 13 }}>
                        {formatSeconds(analysis.durationSec)} · {analysis.width}×{analysis.height} ·{" "}
                        {analysis.fps} fps
                        {analysis.speechRateWpm ? ` · ~${Math.round(analysis.speechRateWpm)} từ/phút` : ""}
                        {analysis.estimatedChapters ? ` · ~${analysis.estimatedChapters} nhịp` : ""}
                      </div>
                    ) : null}
                    {analysis?.palette.length ? <Swatches palette={Object.fromEntries(analysis.palette.map((color, index) => [`c${index}`, color]))} /> : null}
                    {sample.error ? (
                      <div className="mono" style={{ color: "var(--red)", fontSize: 13 }}>
                        {sample.error}
                      </div>
                    ) : null}
                    <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                      {sample.status === "failed" ? (
                        <button
                          className="btn"
                          disabled={Boolean(busy)}
                          onClick={() => void retrySample(sample.id)}
                        >
                          Thử lại
                        </button>
                      ) : null}
                      <button
                        className="btn"
                        disabled={Boolean(busy)}
                        onClick={() => void removeSample(sample, false)}
                      >
                        Bỏ khỏi thư viện
                      </button>
                      <button
                        className="btn"
                        disabled={Boolean(busy)}
                        onClick={() => void removeSample(sample, true)}
                      >
                        Xoá tệp
                      </button>
                    </div>
                    {analysis?.visualNotes || analysis?.transcriptExcerpt ? (
                      <details>
                        <summary>Xem phân tích</summary>
                        {analysis?.visualNotes ? (
                          <p style={{ marginTop: 8, fontSize: 14 }}>{analysis.visualNotes}</p>
                        ) : null}
                        {analysis?.transcriptExcerpt ? (
                          <p className="mono" style={{ marginTop: 8, fontSize: 12 }}>
                            “{analysis.transcriptExcerpt}”
                          </p>
                        ) : null}
                        {analysis?.warnings.length ? (
                          <ul style={{ margin: "8px 0 0 18px", padding: 0, fontSize: 13 }}>
                            {analysis.warnings.map((warning) => (
                              <li key={warning}>{warning}</li>
                            ))}
                          </ul>
                        ) : null}
                      </details>
                    ) : null}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>

      <section className="card card-pad">
        <div className="section-head">
          <div>
            <h2>Luật đang dùng · {active.id}</h2>
            <p className="lede" style={{ marginTop: 4 }}>
              Video mới sẽ dùng luật này. Video cũ giữ đúng luật tại lúc tạo.
            </p>
          </div>
          <span className="badge teal">{active.summary}</span>
        </div>
        <div
          style={{
            display: "grid",
            gap: 12,
            gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))",
            marginTop: 14,
          }}
        >
          <div className="mono">
            {active.limits.chapters} chương · {active.limits.narrationWordsMin}–{active.limits.narrationWordsMax} từ
            <br />
            ≤{active.limits.captionCharsMax} ký tự · {active.limits.durationSecMin}–{active.limits.durationSecMax}s
          </div>
          <Swatches palette={active.palette} />
          <div className="mono">
            {active.structure.map((beat) => beat.label).join(" → ")}
          </div>
        </div>
        <details style={{ marginTop: 12 }}>
          <summary>Chi tiết luật</summary>
          <div style={{ display: "grid", gap: 8, marginTop: 10 }}>
            <p>{active.visual.brief}</p>
            <p>{active.language.tone}</p>
            <ul style={{ margin: "0 0 0 18px", padding: 0 }}>
              {active.language.rules.map((rule) => (
                <li key={rule}>{rule}</li>
              ))}
            </ul>
            <p className="mono" style={{ fontSize: 12 }}>
              Layout: {active.visual.layoutPolicy.allowed.join(", ")}
            </p>
          </div>
        </details>
      </section>

      <section className="card card-pad">
        <div className="section-head">
          <div>
            <h2>Chốt format mới</h2>
            <p className="lede" style={{ marginTop: 4 }}>
              Mỗi lần mẫu hoặc yêu cầu thay đổi, trợ lý tạo một bản nháp. Bạn duyệt xong mới áp dụng.
            </p>
          </div>
        </div>

        {!draft ? (
          <div style={{ display: "grid", gap: 12, marginTop: 14 }}>
            <label className="mono" htmlFor="format-instruction">
              Bạn muốn đổi gì?
            </label>
            <textarea
              id="format-instruction"
              className="input"
              rows={4}
              value={instruction}
              onChange={(event) => setInstruction(event.target.value)}
              placeholder="Ví dụ: Nhịp nhanh hơn một chút, caption ngắn hơn, vẫn giữ 8 chương và kết bằng câu hỏi."
              style={{ resize: "vertical" }}
            />
            <div>
              <div className="mono" style={{ marginBottom: 8 }}>
                Dùng video mẫu:
              </div>
              <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
                {readySamples.map((sample) => (
                  <label key={sample.id} className="badge" style={{ cursor: "pointer" }}>
                    <input
                      type="checkbox"
                      checked={selected.includes(sample.hash)}
                      onChange={(event) =>
                        setSelected((current) =>
                          event.target.checked
                            ? [...current, sample.hash]
                            : current.filter((hash) => hash !== sample.hash),
                        )
                      }
                      style={{ marginRight: 6 }}
                    />
                    {sample.fileName}
                  </label>
                ))}
                {readySamples.length === 0 ? (
                  <span className="mono">Chưa có mẫu sẵn sàng.</span>
                ) : null}
              </div>
            </div>
            <button
              className="btn btn-primary"
              disabled={Boolean(busy) || instruction.trim().length < 10 || selected.length === 0}
              onClick={() => void createDraft()}
            >
              {busy === "draft" ? "Đang gửi…" : "Nhờ trợ lý chốt format"}
            </button>
          </div>
        ) : null}

        {draft ? (
          <div style={{ display: "grid", gap: 14, marginTop: 14 }}>
            <div style={{ display: "flex", justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
              <div>
                <strong>Bản nháp {draft.id}</strong>
                <div className="mono" style={{ fontSize: 13 }}>
                  {when(draft.createdAt)} · dựa trên {draft.baseVersion}
                </div>
              </div>
              <span className="badge yellow">
                {draft.status === "queued"
                  ? "Đang chờ trợ lý"
                  : draft.status === "running"
                    ? "Trợ lý đang đọc mẫu"
                    : draft.status === "ready"
                      ? "Chờ bạn duyệt"
                      : "Lỗi"}
              </span>
            </div>

            {draft.status === "queued" || draft.status === "running" ? (
              <p className="lede">
                Trợ lý đang đọc video mẫu và so sánh với luật hiện tại. Bạn có thể để tab này mở.
              </p>
            ) : null}

            {draft.status === "failed" ? (
              <div className="alert">
                <div>{draft.error ?? "Trợ lý không tạo được bản nháp."}</div>
                <div style={{ marginTop: 10, display: "flex", gap: 8 }}>
                  <button className="btn" onClick={() => void discard(draft.id)}>
                    Huỷ
                  </button>
                </div>
              </div>
            ) : null}

            {draft.proposed ? (
              <>
                <div>
                  <strong>Tóm tắt</strong>
                  <p style={{ marginTop: 6 }}>{draft.proposed.summary}</p>
                </div>
                {draft.rationale ? (
                  <div>
                    <strong>Vì sao trợ lý chọn như vậy</strong>
                    <p style={{ marginTop: 6 }}>{draft.rationale}</p>
                  </div>
                ) : null}
                <Diff before={active} after={draft.proposed} />
                {draft.warnings.length ? (
                  <div className="alert">
                    <div>
                      <strong>Lưu ý</strong>
                      <ul style={{ margin: "8px 0 0 18px", padding: 0 }}>
                        {draft.warnings.map((warning) => (
                          <li key={warning}>{warning}</li>
                        ))}
                      </ul>
                    </div>
                  </div>
                ) : null}
                <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                  <button
                    className="btn btn-primary"
                    disabled={Boolean(busy)}
                    onClick={() => void publish(draft.id)}
                  >
                    {busy === "publish" ? "Đang áp dụng…" : "Áp dụng luật mới"}
                  </button>
                  <button className="btn" disabled={Boolean(busy)} onClick={() => void discard(draft.id)}>
                    Huỷ nháp
                  </button>
                </div>
              </>
            ) : null}
          </div>
        ) : null}
      </section>

      <section className="card card-pad">
        <h2>Lịch sử luật</h2>
        <div style={{ display: "grid", gap: 10, marginTop: 12 }}>
          {versions
            .slice()
            .sort((a, b) => b.id.localeCompare(a.id, undefined, { numeric: true }))
            .map((version) => (
              <div
                key={version.id}
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  gap: 12,
                  borderBottom: "1px solid var(--line)",
                  paddingBottom: 10,
                  flexWrap: "wrap",
                }}
              >
                <div>
                  <strong>{version.id}</strong>{" "}
                  <span className="mono" style={{ fontSize: 13 }}>
                    {when(version.createdAt)}
                  </span>
                  <div style={{ fontSize: 14, marginTop: 4 }}>{version.summary}</div>
                </div>
                <span className={`badge ${version.status === "active" ? "teal" : ""}`}>
                  {version.status === "active" ? "Đang dùng" : "Lưu trữ"}
                </span>
              </div>
            ))}
        </div>
      </section>
    </div>
  );
}
