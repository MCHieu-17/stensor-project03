import type { FormatProfile } from "@contracts/types";
import { LIMIT_LABELS, Swatches } from "./shared";

/** So sánh luật đang dùng với luật đề xuất; chỗ thay đổi tô màu nhấn. */
export function Diff({ before, after }: { before: FormatProfile; after: FormatProfile }) {
  const changedLimits = LIMIT_LABELS.filter(([key]) => before.limits[key] !== after.limits[key]);
  return (
    <div className="grid gap-5">
      <div>
        <h4 className="mb-2 text-sm font-semibold">Giới hạn thay đổi</h4>
        {changedLimits.length ? (
          <div className="overflow-x-auto rounded-md border border-border">
            <table className="w-full text-sm">
              <thead className="bg-muted text-left text-[13px] text-muted-foreground">
                <tr>
                  <th className="px-3 py-2 font-semibold">Mục</th>
                  <th className="px-3 py-2 font-semibold">Hiện tại</th>
                  <th className="px-3 py-2 font-semibold">Luật mới</th>
                </tr>
              </thead>
              <tbody>
                {changedLimits.map(([key, label]) => (
                  <tr key={key} className="border-t border-border">
                    <td className="px-3 py-2">{label}</td>
                    <td className="px-3 py-2">{String(before.limits[key])}</td>
                    <td className="px-3 py-2 font-semibold text-primary">{String(after.limits[key])}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">Không đổi giới hạn số chương, từ, ký tự.</p>
        )}
      </div>

      <div>
        <h4 className="mb-2 text-sm font-semibold">Cấu trúc kể chuyện</h4>
        <ol className="grid list-decimal gap-1 pl-5 text-sm">
          {after.structure.map((beat, index) => {
            const old = before.structure[index];
            const changed = !old || old.label !== beat.label || old.goal !== beat.goal;
            return (
              <li key={beat.key} className={changed ? "font-semibold text-primary" : undefined}>
                {beat.label} — <span className="font-normal">{beat.goal}</span>
              </li>
            );
          })}
        </ol>
      </div>

      <div className="grid gap-3 sm:grid-cols-2">
        <div>
          <h4 className="mb-2 text-sm font-semibold">Màu hiện tại</h4>
          <Swatches palette={before.palette} />
        </div>
        <div>
          <h4 className="mb-2 text-sm font-semibold">Màu luật mới</h4>
          <Swatches palette={after.palette} />
        </div>
      </div>

      <div>
        <h4 className="mb-1 text-sm font-semibold">Nhịp hình ảnh</h4>
        <p className="text-sm text-muted-foreground">
          Mở bài: {after.visual.layoutPolicy.first.join(", ")} · Kết bài: {after.visual.layoutPolicy.last.join(", ")} ·
          Tối thiểu {after.visual.layoutPolicy.minDistinct} bố cục
        </p>
      </div>

      <details className="rounded-md border border-border">
        <summary className="cursor-pointer px-3 py-2 text-sm font-semibold">Luật ngôn ngữ mới</summary>
        <div className="grid gap-2 border-t border-border px-3 py-3 text-sm">
          <p>{after.language.tone}</p>
          <ul className="list-disc pl-5">
            {after.language.rules.map((rule) => (
              <li key={rule}>{rule}</li>
            ))}
          </ul>
        </div>
      </details>
    </div>
  );
}
