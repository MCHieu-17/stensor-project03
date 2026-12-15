"use client";

import { Button } from "@/components/ui/button";
import { when, type RuleHealth, type SignalView } from "./shared";

/** Corrections the reviewer already gave, waiting to become a proposal to change the rules. */
export function FeedbackSignals({
  signals,
  health,
  busy,
  onSuggest,
}: {
  signals: SignalView[];
  health: RuleHealth | null;
  busy: string | null;
  onSuggest: () => void;
}) {
  return (
    <section aria-labelledby="signals-title" className="grid gap-3 border-t pt-5">
      <div>
        <h3 id="signals-title" className="text-subheading font-semibold">
          Góp ý của bạn gần đây
        </h3>
        <p className="mt-1 text-ui text-muted-foreground">
          Mỗi lần bạn sửa video hoặc viết lại phương án, hệ thống nhớ góp ý đó. Khi có nhiều góp ý cùng một hướng, bạn có
          thể nhờ hệ thống đề xuất sửa luật. Luật chỉ đổi khi bạn bấm áp dụng.
        </p>
        {health && health.attempts > 0 ? (
          <p className="mt-1 text-ui text-muted-foreground">
            {health.days} ngày qua: {health.attempts} lần viết phương án
            {health.incomplete ? `, ${health.incomplete} lần chưa đủ 3 phương án` : ""}
            {health.failed ? `, ${health.failed} lần lỗi` : ""}.
          </p>
        ) : null}
      </div>

      {signals.length === 0 ? (
        <p className="text-ui text-muted-foreground">Chưa có góp ý nào chờ gom.</p>
      ) : (
        <>
          <ul className="grid gap-1.5 text-ui">
            {signals.slice(0, 4).map((signal) => (
              <li key={signal.id} className="min-w-0">
                <span className="text-muted-foreground">{signal.label} · {when(signal.at)}: </span>
                <span className="break-words">{signal.text}</span>
              </li>
            ))}
          </ul>
          {signals.length > 4 ? (
            <p className="text-ui text-muted-foreground">Và {signals.length - 4} góp ý khác.</p>
          ) : null}
          <div>
            <Button loading={busy === "suggest"} disabled={Boolean(busy)} onClick={onSuggest}>
              Đề xuất sửa luật từ {signals.length} góp ý
            </Button>
          </div>
        </>
      )}
    </section>
  );
}
