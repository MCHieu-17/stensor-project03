import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import type { Scene } from "../types";
import { C, FONT_BODY, FONT_MONO, shadow, stroke } from "../theme";
import { BodyText, Card, Dot, MonoLabel, Pill, useSpringIn } from "../components/parts";
import { Illustration } from "../illustrations";
import { BarChartScene, CanvasScene, ChatBubblesScene, ChecklistScene, KineticTextScene, ProcessFlowScene } from "./motion-layouts";

const CONTENT_WIDTH = 952;

function useCountUp(target: string, delay = 6, duration = 24): string {
  const frame = useCurrentFrame();
  if (!/^\d+$/.test(target)) return target;
  const value = Number(target);
  const p = interpolate(frame - delay, [0, duration], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  return String(Math.round(value * p));
}

function progressIn(delay = 6, duration = 30): number {
  const frame = useCurrentFrame();
  return interpolate(frame - delay, [0, duration], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
}

/* ------------------------------------------------------------------ */

type HookAnalogy = Extract<Scene, { layout: "hookAnalogy" }>;
const HookAnalogyScene: React.FC<{ scene: HookAnalogy }> = ({ scene }) => {
  const payoff = useSpringIn(10, 18);
  const note = useSpringIn(22, 16);
  return (
    <div style={{ display: "flex", flexDirection: "column", width: "100%" }}>
      <Card delay={2} style={{ height: 560, overflow: "hidden" }}>
        {scene.badge ? (
          <Pill style={{ position: "absolute", top: 24, left: 26 }} size={24}>
            {scene.badge}
          </Pill>
        ) : null}

        <Illustration
          name={scene.illustration}
          size={392}
          style={{ position: "absolute", left: 42, bottom: 26 }}
        />

        <div
          style={{
            position: "absolute",
            right: 46,
            top: 96,
            transform: `rotate(-2deg) ${payoff.transform}`,
            opacity: payoff.opacity,
            fontFamily: `${FONT_BODY}, sans-serif`,
            fontWeight: 800,
            fontSize: 68,
            color: C.coral,
            lineHeight: 1,
          }}
        >
          {scene.payoff}
        </div>

        {scene.sideNote ? (
          <div
            style={{
              position: "absolute",
              right: 46,
              top: 196,
              maxWidth: 330,
              transform: note.transform,
              opacity: note.opacity,
            }}
          >
            <Pill tone="paper" size={22}>
              {scene.sideNote}
            </Pill>
          </div>
        ) : null}

      </Card>

      <div style={{ display: "flex", alignItems: "center", gap: 20, marginTop: 34 }}>
        <svg width="86" height="34" viewBox="0 0 86 34">
          <path d="M4 17 H64" stroke={C.coral} strokeWidth="5" strokeLinecap="round" />
          <path d="M58 6 L76 17 L58 28" stroke={C.coral} strokeWidth="5" fill="none" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
        <BodyText size={34} weight={600} style={{ opacity: 0.8 }}>
          {scene.supportingText ?? scene.sideNote ?? scene.payoff}
        </BodyText>
      </div>
    </div>
  );
};

/* ------------------------------------------------------------------ */

type DefinitionCard = Extract<Scene, { layout: "definitionCard" }>;
const DefinitionCardScene: React.FC<{ scene: DefinitionCard }> = ({ scene }) => {
  const chips = scene.chips ?? [];
  return (
    <Card delay={2} style={{ height: 460, display: "flex", alignItems: "center", gap: 44, padding: "0 54px" }}>
      <Illustration name={scene.icon} size={216} />
      <div style={{ display: "flex", flexDirection: "column", gap: 14, flex: 1 }}>
        <BodyText size={58} weight={800} style={{ letterSpacing: "-0.02em", lineHeight: 1.05 }}>
          {scene.term}
        </BodyText>
        <BodyText size={32} weight={600} style={{ opacity: 0.72 }}>
          {scene.subtitle}
        </BodyText>
        {chips.length ? (
          <div style={{ display: "flex", gap: 10, marginTop: 10 }}>
            {chips.map((chip, i) => (
              <Pill key={i} tone="paper" size={20}>
                {chip}
              </Pill>
            ))}
          </div>
        ) : null}
      </div>
    </Card>
  );
};

/* ------------------------------------------------------------------ */

type FlowDiagram = Extract<Scene, { layout: "flowDiagram" }>;
const FlowDiagramScene: React.FC<{ scene: FlowDiagram }> = ({ scene }) => {
  const arrow = useSpringIn(18, 10);
  const panel = (label: string, illustration: string, delay: number, tone: "paper" | "sky") => (
    <Card delay={delay} style={{ flex: 1, height: 500, overflow: "hidden" }}>
      <Pill
        tone={tone === "sky" ? "blue" : "paper"}
        size={21}
        style={{ position: "absolute", top: 22, left: 22 }}
      >
        {label}
      </Pill>
      <Illustration
        name={illustration}
        size={300}
        style={{ position: "absolute", left: 0, right: 0, bottom: 34, margin: "0 auto" }}
      />
    </Card>
  );

  return (
    <div style={{ display: "flex", alignItems: "center", gap: 16, width: "100%" }}>
      {panel(scene.leftLabel, scene.leftIllustration, 2, "paper")}
      <div style={{ width: 96, display: "flex", flexDirection: "column", alignItems: "center", gap: 10, opacity: arrow.opacity, transform: arrow.transform }}>
        <svg width="92" height="44" viewBox="0 0 92 44">
          <path d="M4 22 H72" stroke={C.navy} strokeWidth="5" strokeLinecap="round" />
          <path d="M62 8 L82 22 L62 36" stroke={C.navy} strokeWidth="5" fill="none" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
        {scene.arrowLabel ? <MonoLabel size={20} color={C.coral}>{scene.arrowLabel}</MonoLabel> : null}
      </div>
      {panel(scene.rightLabel, scene.rightIllustration, 12, "sky")}
    </div>
  );
};

/* ------------------------------------------------------------------ */

type PromptWorld = Extract<Scene, { layout: "promptWorld" }>;
const PromptWorldScene: React.FC<{ scene: PromptWorld }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const typed = Math.min(scene.prompt.length, Math.floor(frame / 2.2));
  const caret = Math.floor(frame / 15) % 2 === 0;
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 24, width: "100%" }}>
      {scene.badge ? (
        <div>
          <Pill tone="coral" size={23}>
            {scene.badge}
          </Pill>
        </div>
      ) : null}

      <div
        style={{
          background: C.paper,
          border: `${stroke}px solid ${C.navy}`,
          borderRadius: 24,
          boxShadow: shadow,
          padding: "26px 30px",
          display: "flex",
          alignItems: "center",
          gap: 16,
          fontFamily: `${FONT_MONO}, monospace`,
          fontSize: 34,
          color: C.navy,
        }}
      >
        <span style={{ color: C.coral, fontSize: 40 }}>›</span>
        <span style={{ whiteSpace: "nowrap", overflow: "hidden" }}>
          {scene.prompt.slice(0, typed)}
          <span
            style={{
              display: "inline-block",
              width: 3,
              height: 38,
              background: C.navy,
              marginLeft: 4,
              verticalAlign: "-6px",
              opacity: caret ? 1 : 0,
            }}
          />
        </span>
      </div>

      <Card delay={6} style={{ height: 400, display: "flex", alignItems: "center", justifyContent: "center" }}>
        <Illustration name={scene.illustration} size={330} />
        {scene.note ? (
          <div style={{ position: "absolute", right: 32, bottom: 26 }}>
            <MonoLabel size={21} color={C.muted}>
              {scene.note}
            </MonoLabel>
          </div>
        ) : null}
      </Card>
    </div>
  );
};

/* ------------------------------------------------------------------ */

type StatHero = Extract<Scene, { layout: "statHero" }>;
const StatHeroScene: React.FC<{ scene: StatHero }> = ({ scene }) => {
  const value = useCountUp(scene.value);
  return (
    <Card delay={2} style={{ height: 470, display: "flex", flexDirection: "column", justifyContent: "center", alignItems: "center", gap: 18 }}>
      <div style={{ display: "flex", alignItems: "baseline", gap: 18 }}>
        <span
          style={{
            fontFamily: `${FONT_BODY}, sans-serif`,
            fontWeight: 800,
            fontSize: 176,
            lineHeight: 0.9,
            color: C.coral,
            letterSpacing: "-0.04em",
          }}
        >
          {value}
        </span>
        <span style={{ fontFamily: `${FONT_BODY}, sans-serif`, fontWeight: 700, fontSize: 40, color: C.navy }}>
          {scene.unit}
        </span>
      </div>
      <BodyText size={34} weight={600} style={{ textAlign: "center", maxWidth: 780 }}>
        {scene.label}
      </BodyText>
      {scene.note ? (
        <MonoLabel size={22} style={{ textAlign: "center", maxWidth: 780, textTransform: "none", letterSpacing: "0.02em" }}>
          {scene.note}
        </MonoLabel>
      ) : null}
    </Card>
  );
};

/* ------------------------------------------------------------------ */

type CountGrid = Extract<Scene, { layout: "countGrid" }>;
const CountGridScene: React.FC<{ scene: CountGrid }> = ({ scene }) => {
  const value = useCountUp(scene.value);
  const p = progressIn(8, 32);
  const cols = scene.total > 130 ? 20 : 10;
  const rows = Math.ceil(scene.total / cols);
  const gap = 5;
  const gridWidth = 820;
  const gridHeight = 514;
  const cell = Math.min(
    46,
    (gridHeight - gap * (rows - 1)) / rows,
    (gridWidth - gap * (cols - 1)) / cols,
  );
  const shown = Math.round(scene.filled * p);

  return (
    <Card delay={2} style={{ height: 764, padding: "34px 46px", display: "flex", flexDirection: "column", gap: 18 }}>
      <div style={{ display: "flex", alignItems: "baseline", gap: 16 }}>
        <span
          style={{
            fontFamily: `${FONT_BODY}, sans-serif`,
            fontWeight: 800,
            fontSize: 118,
            lineHeight: 0.9,
            color: C.coral,
            letterSpacing: "-0.04em",
          }}
        >
          {value}
        </span>
        <BodyText size={30} weight={600} style={{ opacity: 0.8 }}>
          {scene.label}
        </BodyText>
      </div>

      <div
        style={{
          display: "grid",
          gridTemplateColumns: `repeat(${cols}, ${cell}px)`,
          gap,
          marginTop: 4,
          justifyContent: "center",
          height: gridHeight,
          alignContent: "start",
        }}
      >
        {Array.from({ length: scene.total }).map((_, i) => (
          <div
            key={i}
            style={{
              width: cell,
              height: cell,
              borderRadius: 5,
              background: i < shown ? C.coral : C.periwinkleSoft,
              border: `1.5px solid ${C.navy}`,
              opacity: i < shown ? 1 : 0.75,
            }}
          />
        ))}
      </div>

      <MonoLabel size={20} color={C.muted} style={{ textAlign: "right", textTransform: "none", letterSpacing: "0.02em" }}>
        {scene.filled} / {scene.total} ô
      </MonoLabel>
    </Card>
  );
};

/* ------------------------------------------------------------------ */

type CapabilityMeter = Extract<Scene, { layout: "capabilityMeter" }>;
const CapabilityMeterScene: React.FC<{ scene: CapabilityMeter }> = ({ scene }) => {
  const p = progressIn(10, 34);
  const value = useCountUp(scene.value, 8, 30);
  return (
    <Card delay={2} style={{ height: 500, padding: "46px 52px", display: "flex", flexDirection: "column", gap: 22 }}>
      <div style={{ display: "flex", alignItems: "baseline", gap: 16 }}>
        <span
          style={{
            fontFamily: `${FONT_BODY}, sans-serif`,
            fontWeight: 800,
            fontSize: 128,
            lineHeight: 0.9,
            color: C.coral,
            letterSpacing: "-0.04em",
          }}
        >
          {value}
        </span>
        <span style={{ fontFamily: `${FONT_BODY}, sans-serif`, fontWeight: 700, fontSize: 38 }}>{scene.unit}</span>
      </div>
      <BodyText size={32} weight={600} style={{ opacity: 0.8 }}>
        {scene.label}
      </BodyText>

      <div style={{ marginTop: 8 }}>
        <div
          style={{
            height: 46,
            borderRadius: 23,
            border: `${stroke}px solid ${C.navy}`,
            background: C.periwinkleSoft,
            overflow: "hidden",
          }}
        >
          <div
            style={{
              width: `${scene.percent * p}%`,
              height: "100%",
              background: C.teal,
              borderRadius: 20,
            }}
          />
        </div>
        <div style={{ display: "flex", justifyContent: "space-between", marginTop: 10 }}>
          <MonoLabel size={20}>0%</MonoLabel>
          <MonoLabel size={20}>50%</MonoLabel>
          <MonoLabel size={20}>100%</MonoLabel>
        </div>
      </div>

      {scene.note ? (
        <MonoLabel size={22} color={C.muted} style={{ textTransform: "none", letterSpacing: "0.02em" }}>
          {scene.note}
        </MonoLabel>
      ) : null}
    </Card>
  );
};

/* ------------------------------------------------------------------ */

type TimelineScene = Extract<Scene, { layout: "timeline" }>;

const TimelineItem: React.FC<{
  index: number;
  item: { year: string; label: string };
}> = ({ index, item }) => {
  const anim = useSpringIn(6 + index * 7, 14);
  return (
    <div
      style={{
        flex: 1,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        position: "relative",
        opacity: anim.opacity,
        transform: anim.transform,
      }}
    >
      <div style={{ height: 70, display: "flex", alignItems: "flex-end" }}>
        <Pill tone="paper" size={21}>
          {item.year}
        </Pill>
      </div>
      <div
        style={{
          width: 30,
          height: 30,
          borderRadius: 30,
          background: index === 0 ? C.coral : C.yellow,
          border: `${stroke}px solid ${C.navy}`,
          marginTop: 44,
          zIndex: 2,
        }}
      />
      <BodyText
        size={26}
        weight={600}
        style={{ marginTop: 24, textAlign: "center", maxWidth: 190, lineHeight: 1.3 }}
      >
        {item.label}
      </BodyText>
    </div>
  );
};

const TimelineScene: React.FC<{ scene: TimelineScene }> = ({ scene }) => {
  const p = progressIn(6, 30);
  const step = 100 / scene.items.length;
  return (
    <Card delay={2} style={{ height: 460, padding: "40px 46px" }}>
      <div style={{ position: "relative", display: "flex", height: 350 }}>
        <div
          style={{
            position: "absolute",
            top: 129,
            left: `${step / 2}%`,
            height: 6,
            width: `${step * (scene.items.length - 1) * p}%`,
            background: C.navy,
            borderRadius: 3,
            opacity: 0.35,
          }}
        />
        {scene.items.map((item, i) => (
          <TimelineItem key={i} item={item} index={i} />
        ))}
      </div>
    </Card>
  );
};

/* ------------------------------------------------------------------ */

type ComparisonSplit = Extract<Scene, { layout: "comparisonSplit" }>;
const ComparisonSplitScene: React.FC<{ scene: ComparisonSplit }> = ({ scene }) => {
  const leftGood = scene.leftTone === "good";
  const column = (
    title: string,
    items: string[],
    good: boolean,
  ) => (
    <div style={{ flex: 1, padding: "38px 38px 30px", display: "flex", flexDirection: "column" }}>
      <MonoLabel size={23} style={{ marginBottom: 22 }}>
        {title}
      </MonoLabel>
      <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
        {items.map((item, i) => (
          <div
            key={i}
            style={{
              display: "flex",
              alignItems: "center",
              gap: 14,
              border: `2.5px solid ${C.navy}`,
              borderRadius: 14,
              background: C.cream,
              padding: "16px 18px",
            }}
          >
            <Illustration name={good ? "check" : "cross"} size={40} />
            <BodyText size={27} weight={600}>
              {item}
            </BodyText>
          </div>
        ))}
      </div>
    </div>
  );

  return (
    <Card delay={2} style={{ height: 520, display: "flex", padding: 0 }}>
      {column(scene.leftTitle, scene.leftItems, leftGood)}
      <div
        style={{
          width: 2,
          borderLeft: `2px dashed color-mix(in srgb, ${C.navy} 25%, transparent)`,
          margin: "44px 0",
        }}
      />
      {column(scene.rightTitle, scene.rightItems, !leftGood)}
    </Card>
  );
};

/* ------------------------------------------------------------------ */

type QuizCards = Extract<Scene, { layout: "quizCards" }>;
type QuizOption = QuizCards["options"][number];

const QuizOptionCard: React.FC<{ option: QuizOption; width: number; index: number }> = ({
  option,
  width,
  index,
}) => (
  <Card
    delay={2 + index * 5}
    style={{
      width,
      flexShrink: 0,
      height: 520,
      background: option.highlight ? C.yellow : C.paper,
      display: "flex",
      flexDirection: "column",
      alignItems: "center",
      justifyContent: "center",
      gap: 14,
      padding: 22,
      marginTop: option.highlight ? -14 : 0,
      marginBottom: option.highlight ? 14 : 0,
    }}
  >
    <Illustration name={option.illustration} size={216} />
    <BodyText size={30} weight={700} style={{ textAlign: "center" }}>
      {option.label}
    </BodyText>
    {option.highlight ? (
      <div style={{ position: "absolute", top: 18, right: 18 }}>
        <Dot color={C.coral} size={16} />
      </div>
    ) : null}
  </Card>
);

const QuizCardsScene: React.FC<{ scene: QuizCards }> = ({ scene }) => {
  const gap = 18;
  const width = (CONTENT_WIDTH - gap * (scene.options.length - 1)) / scene.options.length;
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 26, width: "100%" }}>
      <div>
        <Pill size={24}>{scene.question}</Pill>
      </div>
      <div style={{ display: "flex", gap }}>
        {scene.options.map((option, i) => (
          <QuizOptionCard key={i} option={option} width={width} index={i} />
        ))}
      </div>
    </div>
  );
};

/* ------------------------------------------------------------------ */

type CtaCard = Extract<Scene, { layout: "ctaCard" }>;
const CtaCardScene: React.FC<{ scene: CtaCard }> = ({ scene }) => (
  <Card delay={2} style={{ height: 450, display: "flex", alignItems: "center", gap: 30, padding: "0 44px" }}>
    <Illustration name={scene.illustration} size={188} />
    <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
      <BodyText size={40} weight={800} style={{ letterSpacing: "-0.01em" }}>
        {scene.title}
      </BodyText>
      <BodyText size={34} weight={800} color={C.coral}>
        {scene.action}
      </BodyText>
      <BodyText size={27} weight={600} style={{ opacity: 0.68 }}>
        {scene.subtitle}
      </BodyText>
    </div>
  </Card>
);

/* ------------------------------------------------------------------ */

type BulletIcons = Extract<Scene, { layout: "bulletIcons" }>;
const BulletIconsScene: React.FC<{ scene: BulletIcons }> = ({ scene }) => (
  <Card delay={2} style={{ height: 510, padding: "38px 46px", display: "flex", flexDirection: "column", gap: 20 }}>
    {scene.title ? (
      <BodyText size={40} weight={800} style={{ letterSpacing: "-0.01em" }}>
        {scene.title}
      </BodyText>
    ) : null}
    <div style={{ display: "flex", flexDirection: "column", gap: 0, marginTop: 4 }}>
      {scene.items.map((item, i) => (
        <div
          key={i}
          style={{
            display: "flex",
            alignItems: "center",
            gap: 22,
            padding: "18px 0",
            borderTop:
              i === 0
                ? "none"
                : `2px dashed color-mix(in srgb, ${C.navy} 18%, transparent)`,
          }}
        >
          <Illustration name={item.icon} size={84} />
          <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
            <BodyText size={31} weight={700}>
              {item.title}
            </BodyText>
            {item.text ? (
              <BodyText size={25} weight={600} style={{ opacity: 0.65 }}>
                {item.text}
              </BodyText>
            ) : null}
          </div>
        </div>
      ))}
    </div>
  </Card>
);

/* ------------------------------------------------------------------ */

type HeroCard = Extract<Scene, { layout: "heroCard" }>;
const HeroCardScene: React.FC<{ scene: HeroCard }> = ({ scene }) => (
  <Card delay={2} style={{ height: 580, padding: "44px 50px", position: "relative", overflow: "hidden" }}>
    {scene.badge ? (
      <Pill tone="teal" size={22}>
        {scene.badge}
      </Pill>
    ) : null}
    <BodyText
      size={62}
      weight={800}
      style={{ marginTop: 22, maxWidth: 640, lineHeight: 1.05, letterSpacing: "-0.02em" }}
    >
      {scene.title}
    </BodyText>
    <BodyText size={30} weight={600} style={{ marginTop: 16, maxWidth: 560, opacity: 0.75 }}>
      {scene.subtitle}
    </BodyText>
    <Illustration name={scene.illustration} size={292} style={{ position: "absolute", right: 26, bottom: 20 }} />
    {scene.footnote ? (
      <div style={{ position: "absolute", left: 50, bottom: 30 }}>
        <MonoLabel size={20} style={{ textTransform: "none", letterSpacing: "0.02em" }}>
          {scene.footnote}
        </MonoLabel>
      </div>
    ) : null}
  </Card>
);

/* ------------------------------------------------------------------ */

type QuoteCard = Extract<Scene, { layout: "quoteCard" }>;
const QuoteCardScene: React.FC<{ scene: QuoteCard }> = ({ scene }) => {
  const author = useSpringIn(16, 18);
  return (
    <Card delay={2} style={{ height: 560, padding: "44px 54px", display: "flex", flexDirection: "column", overflow: "hidden" }}>
      <div
        data-st-ignore=""
        style={{
          fontFamily: `${FONT_BODY}, sans-serif`,
          fontWeight: 800,
          fontSize: 190,
          lineHeight: 0.8,
          color: C.coral,
          height: 92,
        }}
      >
        “
      </div>
      <BodyText size={scene.quote.length > 80 ? 40 : 48} weight={700} style={{ marginTop: 8, lineHeight: 1.22, letterSpacing: "-0.01em" }}>
        {scene.quote}
      </BodyText>
      <div style={{ marginTop: "auto", display: "flex", alignItems: "center", gap: 18, ...author }}>
        <div style={{ width: 8, alignSelf: "stretch", background: C.coral, borderRadius: 4 }} />
        <div>
          <BodyText size={32} weight={800}>
            {scene.author}
          </BodyText>
          {scene.role ? (
            <BodyText size={25} weight={600} style={{ opacity: 0.65 }}>
              {scene.role}
            </BodyText>
          ) : null}
        </div>
      </div>
    </Card>
  );
};

/* ------------------------------------------------------------------ */

type EntityGrid = Extract<Scene, { layout: "entityGrid" }>;
const EntityTile: React.FC<{ item: EntityGrid["items"][number]; index: number; columns: number }> = ({ item, index, columns }) => {
  const anim = useSpringIn(6 + index * 4, 18);
  const tones = [C.blue, C.yellow, C.teal, C.coral];
  return (
    <div
      style={{
        width: `calc(${100 / columns}% - ${(14 * (columns - 1)) / columns}px)`,
        border: `2.5px solid ${C.navy}`,
        borderRadius: 18,
        background: C.cream,
        padding: "18px 16px 16px",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: 8,
        boxSizing: "border-box",
        ...anim,
      }}
    >
      {item.icon ? (
        <Illustration name={item.icon} size={104} />
      ) : (
        <div
          style={{
            width: 84,
            height: 84,
            borderRadius: 84,
            background: tones[index % tones.length],
            border: `2.5px solid ${C.navy}`,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            fontFamily: `${FONT_BODY}, sans-serif`,
            fontWeight: 800,
            fontSize: 40,
            color: C.navy,
          }}
        >
          {item.name.charAt(0).toUpperCase()}
        </div>
      )}
      <BodyText size={29} weight={800} style={{ textAlign: "center" }}>
        {item.name}
      </BodyText>
      {item.note ? (
        <BodyText size={22} weight={600} style={{ textAlign: "center", opacity: 0.65 }}>
          {item.note}
        </BodyText>
      ) : null}
    </div>
  );
};

const EntityGridScene: React.FC<{ scene: EntityGrid }> = ({ scene }) => {
  const columns = scene.items.length <= 4 ? 2 : 3;
  return (
    <Card delay={2} style={{ height: 600, padding: "34px 36px", display: "flex", flexDirection: "column", gap: 22 }}>
      {scene.title ? (
        <BodyText size={38} weight={800} style={{ letterSpacing: "-0.01em" }}>
          {scene.title}
        </BodyText>
      ) : null}
      <div style={{ display: "flex", flexWrap: "wrap", gap: 14, justifyContent: "center", alignContent: "center", flex: 1 }}>
        {scene.items.map((item, i) => (
          <EntityTile key={i} item={item} index={i} columns={columns} />
        ))}
      </div>
    </Card>
  );
};

/* ------------------------------------------------------------------ */

type CodeSnippet = Extract<Scene, { layout: "codeSnippet" }>;
const CodeSnippetScene: React.FC<{ scene: CodeSnippet }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const caption = useSpringIn(8 + scene.lines.length * 6, 14);
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 24 }}>
      <Card delay={2} style={{ background: C.navy, padding: 0, overflow: "hidden" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 10, padding: "16px 22px", borderBottom: `2px solid color-mix(in srgb, ${C.paper} 22%, transparent)` }}>
          <Dot color={C.coral} size={16} />
          <Dot color={C.yellow} size={16} />
          <Dot color={C.teal} size={16} />
          {scene.title ? (
            <MonoLabel size={20} color={C.paper} style={{ marginLeft: 12, opacity: 0.7, textTransform: "none" }}>
              {scene.title}
            </MonoLabel>
          ) : null}
        </div>
        <div style={{ padding: "26px 30px 32px", display: "flex", flexDirection: "column", gap: 14 }}>
          {scene.lines.map((line, i) => {
            const shown = Math.max(0, Math.min(line.length, Math.round((frame - (6 + i * 6)) * 2.2)));
            return (
              <div
                key={i}
                style={{
                  fontFamily: `${FONT_MONO}, monospace`,
                  fontWeight: 500,
                  fontSize: line.length > 34 ? 28 : 32,
                  color: C.paper,
                  lineHeight: 1.3,
                  whiteSpace: "pre-wrap",
                  wordBreak: "break-word",
                  minHeight: 42,
                }}
              >
                {line.startsWith("#") ? null : <span style={{ color: C.coral }}>$ </span>}
                <span style={{ opacity: line.startsWith("#") ? 0.6 : 1 }}>{line.slice(0, shown)}</span>
              </div>
            );
          })}
        </div>
      </Card>
      {scene.caption ? (
        <div style={caption}>
          <Pill tone="yellow" size={26}>
            {scene.caption}
          </Pill>
        </div>
      ) : null}
    </div>
  );
};

/* ------------------------------------------------------------------ */

type BeforeAfter = Extract<Scene, { layout: "beforeAfter" }>;
const BeforeAfterScene: React.FC<{ scene: BeforeAfter }> = ({ scene }) => {
  const after = useSpringIn(14, 24);
  const panel = (label: string, text: string, tone: "paper" | "teal", muted: boolean) => (
    <div
      style={{
        border: `${stroke}px solid ${C.navy}`,
        borderRadius: 22,
        background: muted ? C.cream : C.paper,
        padding: "26px 32px 30px",
        display: "flex",
        flexDirection: "column",
        gap: 14,
        boxShadow: muted ? "none" : shadow,
      }}
    >
      <div>
        <Pill tone={tone} size={22}>
          {label}
        </Pill>
      </div>
      <BodyText size={37} weight={muted ? 600 : 800} style={{ opacity: muted ? 0.7 : 1, lineHeight: 1.2 }}>
        {text}
      </BodyText>
    </div>
  );
  return (
    <Card delay={2} style={{ padding: "36px 38px", display: "flex", flexDirection: "column", gap: 16, background: C.paper }}>
      {panel(scene.beforeLabel, scene.beforeText, "paper", true)}
      <div style={{ display: "flex", alignItems: "center", justifyContent: "center", gap: 14 }}>
        <div style={{ fontFamily: `${FONT_BODY}, sans-serif`, fontWeight: 800, fontSize: 56, color: C.coral, lineHeight: 1 }}>↓</div>
        {scene.arrowLabel ? <MonoLabel size={22}>{scene.arrowLabel}</MonoLabel> : null}
      </div>
      <div style={after}>{panel(scene.afterLabel, scene.afterText, "teal", false)}</div>
    </Card>
  );
};

/* ------------------------------------------------------------------ */

export const SceneRenderer: React.FC<{ scene: Scene }> = ({ scene }) => {
  const wrapper: React.CSSProperties = {
    width: "100%",
    height: "100%",
    display: "flex",
    flexDirection: "column",
    justifyContent: "center",
  };

  switch (scene.layout) {
    case "hookAnalogy":
      return <div style={wrapper}><HookAnalogyScene scene={scene} /></div>;
    case "definitionCard":
      return <div style={wrapper}><DefinitionCardScene scene={scene} /></div>;
    case "flowDiagram":
      return <div style={wrapper}><FlowDiagramScene scene={scene} /></div>;
    case "promptWorld":
      return <div style={wrapper}><PromptWorldScene scene={scene} /></div>;
    case "statHero":
      return <div style={wrapper}><StatHeroScene scene={scene} /></div>;
    case "countGrid":
      return <div style={wrapper}><CountGridScene scene={scene} /></div>;
    case "capabilityMeter":
      return <div style={wrapper}><CapabilityMeterScene scene={scene} /></div>;
    case "timeline":
      return <div style={wrapper}><TimelineScene scene={scene} /></div>;
    case "comparisonSplit":
      return <div style={wrapper}><ComparisonSplitScene scene={scene} /></div>;
    case "quizCards":
      return <div style={wrapper}><QuizCardsScene scene={scene} /></div>;
    case "ctaCard":
      return <div style={wrapper}><CtaCardScene scene={scene} /></div>;
    case "bulletIcons":
      return <div style={wrapper}><BulletIconsScene scene={scene} /></div>;
    case "heroCard":
      return <div style={wrapper}><HeroCardScene scene={scene} /></div>;
    case "quoteCard":
      return <div style={wrapper}><QuoteCardScene scene={scene} /></div>;
    case "entityGrid":
      return <div style={wrapper}><EntityGridScene scene={scene} /></div>;
    case "codeSnippet":
      return <div style={wrapper}><CodeSnippetScene scene={scene} /></div>;
    case "beforeAfter":
      return <div style={wrapper}><BeforeAfterScene scene={scene} /></div>;
    case "kineticText":
      return <div style={wrapper}><KineticTextScene scene={scene} /></div>;
    case "barChart":
      return <div style={wrapper}><BarChartScene scene={scene} /></div>;
    case "checklist":
      return <div style={wrapper}><ChecklistScene scene={scene} /></div>;
    case "chatBubbles":
      return <div style={wrapper}><ChatBubblesScene scene={scene} /></div>;
    case "processFlow":
      return <div style={wrapper}><ProcessFlowScene scene={scene} /></div>;
    case "canvas":
      return <div style={wrapper}><CanvasScene scene={scene} /></div>;
    default:
      return null;
  }
};
