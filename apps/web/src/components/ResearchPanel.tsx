import type { ResearchRecord, ResearchSource } from "@contracts/types";

function safeUrl(value: string): string | null {
  try {
    const url = new URL(value);
    return url.protocol === "http:" || url.protocol === "https:" ? url.href : null;
  } catch {
    return null;
  }
}

function fmtDate(value?: string): string {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("vi-VN", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  }).format(date);
}

function SourceChip({
  id,
  sources,
}: {
  id: string;
  sources: ResearchSource[];
}) {
  const source = sources.find((item) => item.id === id);
  if (!source) return null;
  return (
    <a className="source-chip" href={`#research-source-${id}`} title={source.publisher}>
      {id}
    </a>
  );
}

export function ResearchPanel({ record }: { record: ResearchRecord }) {
  const bundle = record.bundle;
  if (!bundle) return null;

  return (
    <details className="research-panel">
      <summary>
        <span>Nguồn tham khảo ({bundle.sources.length})</span>
        <span className="mono">cập nhật {fmtDate(bundle.createdAt)}</span>
      </summary>

      {bundle.summary ? <p className="research-summary">{bundle.summary}</p> : null}

      {(bundle.facts ?? []).length ? (
        <div>
          <div className="research-section-title">Dữ kiện chính</div>
          <ul className="research-facts">
            {(bundle.facts ?? []).map((fact, index) => (
              <li key={index}>
                {fact.claim}
                {fact.sourceIds.map((id) => (
                  <SourceChip key={id} id={id} sources={bundle.sources} />
                ))}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {(bundle.numbers ?? []).length ? (
        <div>
          <div className="research-section-title">Số liệu</div>
          <ul className="research-facts">
            {(bundle.numbers ?? []).map((item, index) => (
              <li key={index}>
                <strong>
                  {item.value}
                  {item.unit ? ` ${item.unit}` : ""}
                </strong>
                {item.asOf ? <span className="muted"> ({item.asOf})</span> : null}: {item.context}
                {item.sourceIds.map((id) => (
                  <SourceChip key={id} id={id} sources={bundle.sources} />
                ))}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {(bundle.timeline ?? []).length ? (
        <div>
          <div className="research-section-title">Mốc thời gian</div>
          <ul className="research-facts">
            {(bundle.timeline ?? []).map((item, index) => (
              <li key={index}>
                <span className="mono">{item.date}</span> — {item.event}
                {item.sourceIds.map((id) => (
                  <SourceChip key={id} id={id} sources={bundle.sources} />
                ))}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {(bundle.caveats ?? []).length ? (
        <div className="research-caveats">
          <div className="research-section-title">Lưu ý</div>
          <ul className="research-facts">
            {(bundle.caveats ?? []).map((item, index) => (
              <li key={index}>{item}</li>
            ))}
          </ul>
        </div>
      ) : null}

      <div>
        <div className="research-section-title">Nguồn</div>
        <ul className="research-sources">
          {bundle.sources.map((source) => {
            const url = safeUrl(source.url);
            return (
              <li key={source.id} id={`research-source-${source.id}`}>
                <span className="source-id">{source.id}</span>
                {url ? (
                  <a href={url} target="_blank" rel="noreferrer">
                    {source.title || source.publisher}
                  </a>
                ) : (
                  <span>{source.title || source.publisher}</span>
                )}
                <span className="research-source-meta">
                  {source.publisher}
                  {source.publishedAt ? ` · ${fmtDate(source.publishedAt)}` : ""}
                </span>
              </li>
            );
          })}
        </ul>
      </div>
    </details>
  );
}
