import type { FormatProfile } from "@contracts/types";
import { Section } from "@/components/app/Section";
import { cn } from "@/lib/utils";
import { Disclosure } from "@/components/ui/disclosure";
import { LIMIT_LABELS, MOTION_LABELS, Swatches, showValue } from "./shared";

/** Mỗi nhóm luật là một ô riêng để tách các phần với nhau. */
const PANEL = "grid content-start gap-2 rounded-lg border border-border bg-surface p-5 shadow-card";

export function ActiveRules({ active }: { active: FormatProfile }) {
  return (
    <div className="grid items-start gap-5 lg:grid-cols-2 [&>*]:min-w-0">
      <Section
        title={`Luật đang dùng (${active.id})`}
        description="Video mới dùng luật này. Video cũ giữ đúng luật lúc tạo."
        panel
        className="lg:col-span-2"
      >
        <p className="text-content">{active.summary}</p>
      </Section>

      <section aria-labelledby="rules-limits" className={cn(PANEL, "lg:col-span-2")}>
        <h3 id="rules-limits" className="text-subheading font-semibold">
          Giới hạn
        </h3>
        <dl className="grid gap-x-8 sm:grid-cols-2">
          {LIMIT_LABELS.map(([key, label]) => (
            <div key={key} className="flex justify-between gap-3 border-b border-border py-2 text-ui">
              <dt className="text-muted-foreground">{label}</dt>
              <dd className="font-medium tabular-nums">{active.limits[key]}</dd>
            </div>
          ))}
        </dl>
      </section>

      <section aria-labelledby="rules-structure" className={PANEL}>
        <h3 id="rules-structure" className="text-subheading font-semibold">
          Thư viện nhịp kể chuyện
        </h3>
        <p className="text-meta text-muted-foreground">Gợi ý cho planner; video không bắt buộc đi đủ hay đúng thứ tự (trừ nhịp bắt buộc).</p>
        <ul className="grid list-disc gap-2 pl-5 text-ui marker:text-muted-foreground">
          {active.structure.map((beat) => (
            <li key={beat.key} className="pl-1">
              <span className="font-medium">{beat.label}.</span> <span className="text-muted-foreground">{beat.goal}</span>
              {beat.required ? <span className="ml-2 rounded-sm bg-warn-soft px-1.5 py-0.5 text-caption font-medium text-warn">Bắt buộc</span> : null}
            </li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="rules-motion" className={PANEL}>
        <h3 id="rules-motion" className="text-subheading font-semibold">
          Chuyển động
        </h3>
        <dl className="grid">
          {MOTION_LABELS.map(([key, label]) => (
            <div key={key} className="flex justify-between gap-3 border-b border-border py-2 text-ui">
              <dt className="shrink-0 text-muted-foreground">{label}</dt>
              <dd className="text-right font-medium tabular-nums">{showValue(active.motion?.[key])}</dd>
            </div>
          ))}
        </dl>
      </section>

      <section aria-labelledby="rules-content" className={PANEL}>
        <h3 id="rules-content" className="text-subheading font-semibold">
          Nội dung
        </h3>
        <p className="text-ui">
          <span className="text-muted-foreground">Chủ đề kênh:</span> {active.content?.channelTopic}. <span className="text-muted-foreground">Người xem:</span>{" "}
          {active.content?.audience}.
        </p>
        <p className="text-meta text-muted-foreground">Kiểu mở bài: {active.content?.hookKinds?.map((h) => h.key).join(", ")}</p>
        <p className="text-meta text-muted-foreground">Dáng câu chuyện: {active.content?.storyShapes?.map((s) => s.label).join(", ")}</p>
      </section>

      <section aria-labelledby="rules-palette" className={PANEL}>
        <h3 id="rules-palette" className="text-subheading font-semibold">
          Bảng màu
        </h3>
        <Swatches palette={active.palette} />
      </section>

      <Disclosure title="Chi tiết hình ảnh và ngôn ngữ" className="rounded-lg border border-border bg-surface p-5 shadow-card lg:col-span-2">
        <div className="grid gap-3 text-ui">
          <p>{active.visual.brief}</p>
          <p>{active.language.tone}</p>
          <ul className="list-disc pl-5">
            {active.language.rules.map((rule) => (
              <li key={rule}>{rule}</li>
            ))}
          </ul>
          <p className="text-meta text-muted-foreground">Bố cục cho phép: {active.visual.layoutPolicy.allowed.join(", ")}</p>
        </div>
      </Disclosure>
    </div>
  );
}
