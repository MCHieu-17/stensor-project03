import type { ResearchRecord, ResearchSource } from "@contracts/types";
import { Disclosure } from "@/components/ui/disclosure";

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
    <a className="ml-1 inline-flex items-center rounded-full border border-input px-1.5 align-[1px] text-caption font-medium text-info hover:bg-info-soft" href={`#research-source-${id}`} title={source.publisher}>
      {id}
    </a>
  );
}

export function ResearchPanel({ record }: { record: ResearchRecord }) {
  const bundle = record.bundle;
  if (!bundle) return null;

  return (
    <Disclosure title={`Nguồn tham khảo (${bundle.sources.length})`} meta={`cập nhật ${fmtDate(bundle.createdAt)}`}>
      <div className="grid gap-4 rounded-lg border border-border px-4 py-4 text-ui">
      {bundle.summary ? <p className="leading-relaxed">{bundle.summary}</p> : null}

      {(bundle.facts ?? []).length ? (
        <div>
          <h3 className="mb-1.5 text-meta font-medium text-muted-foreground">Dữ kiện chính</h3>
          <ul className="grid list-disc gap-1.5 pl-5 leading-relaxed">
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
          <h3 className="mb-1.5 text-meta font-medium text-muted-foreground">Số liệu</h3>
          <ul className="grid list-disc gap-1.5 pl-5 leading-relaxed">
            {(bundle.numbers ?? []).map((item, index) => (
              <li key={index}>
                <strong>
                  {item.value}
                  {item.unit ? ` ${item.unit}` : ""}
                </strong>
                {item.asOf ? <span className="text-muted-foreground"> ({item.asOf})</span> : null}: {item.context}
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
          <h3 className="mb-1.5 text-meta font-medium text-muted-foreground">Mốc thời gian</h3>
          <ul className="grid list-disc gap-1.5 pl-5 leading-relaxed">
            {(bundle.timeline ?? []).map((item, index) => (
              <li key={index}>
                <span className="text-meta text-muted-foreground">{item.date}</span> {item.event}
                {item.sourceIds.map((id) => (
                  <SourceChip key={id} id={id} sources={bundle.sources} />
                ))}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {(bundle.caveats ?? []).length ? (
        <div className="text-warn">
          <h3 className="mb-1.5 text-meta font-medium text-muted-foreground">Lưu ý</h3>
          <ul className="grid list-disc gap-1.5 pl-5 leading-relaxed">
            {(bundle.caveats ?? []).map((item, index) => (
              <li key={index}>{item}</li>
            ))}
          </ul>
        </div>
      ) : null}

      <div>
        <h3 className="mb-1.5 text-meta font-medium text-muted-foreground">Nguồn</h3>
        <ul className="grid gap-1.5">
          {bundle.sources.map((source) => {
            const url = safeUrl(source.url);
            return (
              <li key={source.id} id={`research-source-${source.id}`} className="flex flex-wrap items-baseline gap-x-2">
                <span className="text-meta text-muted-foreground">{source.id}</span>
                {url ? (
                  <a href={url} target="_blank" rel="noreferrer" className="font-medium underline underline-offset-2">
                    {source.title || source.publisher}
                  </a>
                ) : (
                  <span>{source.title || source.publisher}</span>
                )}
                <span className="text-meta text-muted-foreground">{source.publisher}</span>
                {source.publishedAt ? <span className="text-meta text-muted-foreground">{fmtDate(source.publishedAt)}</span> : null}
              </li>
            );
          })}
        </ul>
      </div>
      </div>
    </Disclosure>
  );
}
