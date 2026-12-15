import type { FormatProfile } from "@contracts/types";
import { Disclosure } from "@/components/ui/disclosure";
import { LIMIT_LABELS, MOTION_LABELS, Swatches, showValue } from "./shared";

/** So sánh luật đang dùng với luật đề xuất. Chỗ đổi được ghi bằng chữ ("Mới", "Đổi", "Cũ → Mới"), không chỉ bằng màu. */
export function Diff({ before, after }: { before: FormatProfile; after: FormatProfile }) {
  const changedLimits = LIMIT_LABELS.filter(([key]) => before.limits[key] !== after.limits[key]);
  const changedMotion = MOTION_LABELS.filter(([key]) => showValue(before.motion?.[key]) !== showValue(after.motion?.[key]));
  const contentChanges: Array<[string, string, string]> = [
    ["Chủ đề kênh", before.content?.channelTopic, after.content?.channelTopic],
    ["Người xem", before.content?.audience, after.content?.audience],
    ["Kiểu mở bài", before.content?.hookKinds?.map((h) => h.key).join(", "), after.content?.hookKinds?.map((h) => h.key).join(", ")],
    ["Dáng câu chuyện", before.content?.storyShapes?.map((h) => h.label).join(", "), after.content?.storyShapes?.map((h) => h.label).join(", ")],
  ].filter(([, a, b]) => a !== b) as Array<[string, string, string]>;
  return (
    <div className="grid gap-6">
      <section aria-labelledby="diff-limits">
        <h4 id="diff-limits" className="mb-2 text-ui font-semibold">
          Giới hạn thay đổi
        </h4>
        {changedLimits.length ? (
          <div className="overflow-x-auto rounded-md border border-border">
            <table className="w-full text-ui">
              <thead className="bg-muted text-left text-meta text-muted-foreground">
                <tr>
                  <th scope="col" className="px-3 py-2 font-medium">Mục</th>
                  <th scope="col" className="px-3 py-2 font-medium">Cũ → Mới</th>
                </tr>
              </thead>
              <tbody>
                {changedLimits.map(([key, label]) => (
                  <tr key={key} className="border-t border-border">
                    <th scope="row" className="px-3 py-2 text-left font-normal">{label}</th>
                    <td className="px-3 py-2 tabular-nums">
                      <span className="text-muted-foreground">{String(before.limits[key])}</span>
                      <span aria-hidden> → </span>
                      <span className="sr-only"> đổi thành </span>
                      <span className="font-medium">{String(after.limits[key])}</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="text-ui text-muted-foreground">Không đổi giới hạn số chương, từ, ký tự.</p>
        )}
      </section>

      {changedMotion.length || contentChanges.length ? (
        <section aria-labelledby="diff-motion">
          <h4 id="diff-motion" className="mb-2 text-ui font-semibold">
            Chuyển động và nội dung thay đổi
          </h4>
          <div className="overflow-x-auto rounded-md border border-border">
            <table className="w-full text-ui">
              <thead className="bg-muted text-left text-meta text-muted-foreground">
                <tr>
                  <th scope="col" className="px-3 py-2 font-medium">Mục</th>
                  <th scope="col" className="px-3 py-2 font-medium">Cũ → Mới</th>
                </tr>
              </thead>
              <tbody>
                {[
                  ...changedMotion.map(([key, label]) => [label, showValue(before.motion?.[key]), showValue(after.motion?.[key])] as const),
                  ...contentChanges,
                ].map(([label, was, now]) => (
                  <tr key={label} className="border-t border-border">
                    <th scope="row" className="px-3 py-2 text-left font-normal">{label}</th>
                    <td className="px-3 py-2">
                      <span className="text-muted-foreground">{was}</span>
                      <span aria-hidden> → </span>
                      <span className="sr-only"> đổi thành </span>
                      <span className="font-medium">{now}</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : null}

      <section aria-labelledby="diff-structure">
        <h4 id="diff-structure" className="mb-2 text-ui font-semibold">
          Thư viện nhịp kể chuyện
        </h4>
        <ol className="grid list-decimal gap-2 pl-5 text-ui marker:text-muted-foreground">
          {after.structure.map((beat) => {
            const old = before.structure.find((b) => b.key === beat.key);
            const changed = !old || old.label !== beat.label || old.goal !== beat.goal || old.required !== beat.required;
            return (
              <li key={beat.key} className="pl-1">
                <span className="font-medium">{beat.label}.</span> <span className="text-muted-foreground">{beat.goal}</span>
                {changed ? (
                  <span className="ml-2 rounded-sm bg-warn-soft px-1.5 py-0.5 text-caption font-medium text-warn">
                    {old ? "Đã đổi" : "Mới"}
                  </span>
                ) : null}
              </li>
            );
          })}
        </ol>
      </section>

      <div className="grid gap-4 sm:grid-cols-2">
        <section aria-labelledby="diff-pal-old">
          <h4 id="diff-pal-old" className="mb-2 text-ui font-semibold">Màu hiện tại</h4>
          <Swatches palette={before.palette} />
        </section>
        <section aria-labelledby="diff-pal-new">
          <h4 id="diff-pal-new" className="mb-2 text-ui font-semibold">Màu luật mới</h4>
          <Swatches palette={after.palette} />
        </section>
      </div>

      <section aria-labelledby="diff-rhythm">
        <h4 id="diff-rhythm" className="mb-1 text-ui font-semibold">
          Nhịp hình ảnh
        </h4>
        <ul className="grid gap-0.5 text-ui text-muted-foreground">
          <li>Mở bài: {after.visual.layoutPolicy.first.join(", ")}</li>
          <li>Kết bài: {after.visual.layoutPolicy.last.join(", ")}</li>
          <li>Tối thiểu {after.visual.layoutPolicy.minDistinct} bố cục khác nhau</li>
        </ul>
      </section>

      <Disclosure title="Luật ngôn ngữ mới">
        <div className="grid gap-2 text-ui">
          <p>{after.language.tone}</p>
          <ul className="list-disc pl-5">
            {after.language.rules.map((rule) => (
              <li key={rule}>{rule}</li>
            ))}
          </ul>
        </div>
      </Disclosure>
    </div>
  );
}
