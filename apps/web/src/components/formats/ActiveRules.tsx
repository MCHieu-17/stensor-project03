import type { FormatProfile } from "@contracts/types";
import { Section } from "@/components/app/Section";
import { Disclosure } from "@/components/ui/disclosure";
import { LIMIT_LABELS, Swatches } from "./shared";

export function ActiveRules({ active }: { active: FormatProfile }) {
  return (
    <div className="grid max-w-180 gap-8">
      <Section title={`Luật đang dùng (${active.id})`} description="Video mới dùng luật này. Video cũ giữ đúng luật lúc tạo.">
        <p className="text-content">{active.summary}</p>
      </Section>

      <section aria-labelledby="rules-limits" className="grid gap-2">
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

      <section aria-labelledby="rules-structure" className="grid gap-2">
        <h3 id="rules-structure" className="text-subheading font-semibold">
          Cấu trúc kể chuyện
        </h3>
        <ol className="grid list-decimal gap-2 pl-5 text-ui marker:text-muted-foreground">
          {active.structure.map((beat) => (
            <li key={beat.key} className="pl-1">
              <span className="font-medium">{beat.label}.</span> <span className="text-muted-foreground">{beat.goal}</span>
            </li>
          ))}
        </ol>
      </section>

      <section aria-labelledby="rules-palette" className="grid gap-2">
        <h3 id="rules-palette" className="text-subheading font-semibold">
          Bảng màu
        </h3>
        <Swatches palette={active.palette} />
      </section>

      <Disclosure title="Chi tiết hình ảnh và ngôn ngữ">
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
