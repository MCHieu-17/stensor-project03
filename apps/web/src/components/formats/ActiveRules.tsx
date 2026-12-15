import type { FormatProfile } from "@contracts/types";
import { Card, CardContent } from "@/components/ui/card";
import { LIMIT_LABELS, Swatches } from "./shared";

export function ActiveRules({ active }: { active: FormatProfile }) {
  return (
    <div className="grid gap-5">
      <Card>
        <CardContent className="grid gap-5">
          <div>
            <h2 className="text-base font-semibold">Luật đang dùng · {active.id}</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              Video mới sẽ dùng luật này. Video cũ giữ đúng luật tại lúc tạo.
            </p>
            <p className="mt-3 rounded-md bg-primary-soft px-3 py-2 text-sm font-semibold text-primary">{active.summary}</p>
          </div>

          <div>
            <h3 className="mb-2 text-sm font-semibold">Giới hạn</h3>
            <dl className="grid gap-x-8 gap-y-1.5 sm:grid-cols-2">
              {LIMIT_LABELS.map(([key, label]) => (
                <div key={key} className="flex justify-between gap-3 border-b border-border py-1.5 text-sm">
                  <dt className="text-muted-foreground">{label}</dt>
                  <dd className="font-semibold">{active.limits[key]}</dd>
                </div>
              ))}
            </dl>
          </div>

          <div>
            <h3 className="mb-2 text-sm font-semibold">Cấu trúc kể chuyện</h3>
            <ol className="grid gap-1.5 text-sm">
              {active.structure.map((beat, index) => (
                <li key={beat.key} className="flex gap-2.5">
                  <span className="flex size-5 shrink-0 items-center justify-center rounded-full bg-muted text-xs font-semibold">
                    {index + 1}
                  </span>
                  <span>
                    <span className="font-semibold">{beat.label}</span>
                    <span className="text-muted-foreground"> — {beat.goal}</span>
                  </span>
                </li>
              ))}
            </ol>
          </div>

          <div>
            <h3 className="mb-2 text-sm font-semibold">Bảng màu</h3>
            <Swatches palette={active.palette} />
          </div>

          <details className="rounded-md border border-border">
            <summary className="cursor-pointer px-3 py-2 text-sm font-semibold">Chi tiết hình ảnh và ngôn ngữ</summary>
            <div className="grid gap-3 border-t border-border px-3 py-3 text-sm">
              <p>{active.visual.brief}</p>
              <p>{active.language.tone}</p>
              <ul className="list-disc pl-5">
                {active.language.rules.map((rule) => (
                  <li key={rule}>{rule}</li>
                ))}
              </ul>
              <p className="text-xs text-muted-foreground">Bố cục: {active.visual.layoutPolicy.allowed.join(", ")}</p>
            </div>
          </details>
        </CardContent>
      </Card>
    </div>
  );
}
