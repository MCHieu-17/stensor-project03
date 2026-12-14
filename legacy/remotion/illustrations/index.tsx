import React from "react";
import { C } from "../theme";

const S = {
  stroke: C.navy,
  strokeWidth: 5,
  strokeLinejoin: "round" as const,
  strokeLinecap: "round" as const,
};

const Face: React.FC<{ cx?: number; cy?: number; r?: number; look?: number }> = ({
  cx = 100,
  cy = 96,
  r = 34,
  look = 0,
}) => (
  <>
    <circle cx={cx} cy={cy} r={r} fill={C.paper} {...S} />
    <path
      d={`M${cx - r + 2} ${cy - 2} a${r - 2} ${r - 2} 0 0 1 ${(r - 2) * 2} 0 z`}
      fill={C.navy}
      stroke={C.navy}
      strokeWidth={4}
    />
    <circle cx={cx - 10 + look} cy={cy + 4} r={3.6} fill={C.navy} />
    <circle cx={cx + 10 + look} cy={cy + 4} r={3.6} fill={C.navy} />
    <path d={`M${cx - 8} ${cy + 16} q8 7 16 0`} fill="none" {...S} strokeWidth={4} />
  </>
);

const Person: React.FC<{ x?: number; y?: number; scale?: number; look?: number }> = ({
  x = 0,
  y = 0,
  scale = 1,
  look = 0,
}) => (
  <g transform={`translate(${x} ${y}) scale(${scale})`}>
    <path d="M56 176 C56 146 76 132 100 132 C124 132 144 146 144 176 Z" fill={C.blue} {...S} />
    <rect x={88} y={124} width={24} height={18} fill={C.paper} {...S} strokeWidth={4} />
    <Face cy={94} r={32} look={look} />
  </g>
);

const IL = {
  person: () => <Person />,

  "person-thinking": () => (
    <g>
      <Person x={-18} y={12} scale={0.92} />
      <circle cx={142} cy={62} r={9} fill={C.paper} {...S} strokeWidth={4} />
      <circle cx={160} cy={44} r={14} fill={C.paper} {...S} strokeWidth={4} />
      <circle cx={178} cy={26} r={20} fill={C.paper} {...S} strokeWidth={4} />
      <circle cx={178} cy={26} r={5} fill={C.coral} />
    </g>
  ),

  "robot-arm": () => (
    <g>
      <rect x={62} y={168} width={78} height={18} rx={9} fill={C.navy} />
      <path d="M96 168 L90 116 L146 72" stroke={C.navy} strokeWidth={28} fill="none" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M96 168 L90 116 L146 72" stroke={C.blue} strokeWidth={18} fill="none" strokeLinecap="round" strokeLinejoin="round" />
      <circle cx={92} cy={140} r={13} fill={C.yellow} {...S} strokeWidth={4} />
      <circle cx={90} cy={116} r={11} fill={C.yellow} {...S} strokeWidth={4} />
      <circle cx={146} cy={72} r={11} fill={C.yellow} {...S} strokeWidth={4} />
      <path d="M152 58 l18 -14 M140 62 l8 -20" {...S} strokeWidth={7} />
      <circle cx={64} cy={118} r={9} fill={C.coral} {...S} strokeWidth={4} />
    </g>
  ),

  car: () => (
    <g>
      <path d="M34 140 C34 122 44 114 62 114 H130 C146 114 160 124 166 140 Z" fill={C.blue} {...S} />
      <path d="M64 114 L82 82 H124 L146 114 Z" fill={C.blue} {...S} />
      <path d="M78 108 L90 90 H120 L136 108 Z" fill={C.sky} {...S} strokeWidth={4} />
      <circle cx={68} cy={142} r={16} fill={C.paper} {...S} />
      <circle cx={68} cy={142} r={6} fill={C.navy} />
      <circle cx={138} cy={142} r={16} fill={C.paper} {...S} />
      <circle cx={138} cy={142} r={6} fill={C.navy} />
      <path d="M20 164 H180" {...S} />
    </g>
  ),

  gamepad: () => (
    <g>
      <path
        d="M58 74 H142 C166 74 178 96 172 122 C168 142 154 150 144 138 L126 116 H74 L56 138 C46 150 32 142 28 122 C22 96 34 74 58 74 Z"
        fill={C.blue}
        {...S}
      />
      <path d="M66 92 V116 M54 104 H78" stroke={C.paper} strokeWidth={6} strokeLinecap="round" />
      <circle cx={140} cy={98} r={8} fill={C.coral} {...S} strokeWidth={4} />
      <circle cx={156} cy={114} r={8} fill={C.yellow} {...S} strokeWidth={4} />
    </g>
  ),

  phone: () => (
    <g>
      <rect x={62} y={22} width={76} height={156} rx={16} fill={C.paper} {...S} />
      <rect x={71} y={40} width={58} height={112} rx={6} fill={C.sky} {...S} strokeWidth={4} />
      <path d="M90 32 H110" stroke={C.navy} strokeWidth={5} strokeLinecap="round" />
      <circle cx={100} cy={166} r={5} fill={C.navy} />
      <path d="M86 70 l30 26 -30 26 z" fill={C.coral} {...S} strokeWidth={4} />
    </g>
  ),

  globe: () => (
    <g>
      <circle cx={100} cy={100} r={62} fill={C.blue} {...S} />
      <ellipse cx={100} cy={100} rx={26} ry={62} fill="none" stroke={C.paper} strokeWidth={4} />
      <ellipse cx={100} cy={100} rx={50} ry={62} fill="none" stroke={C.paper} strokeWidth={4} opacity={0.5} />
      <path d="M40 84 H160 M40 116 H160" stroke={C.paper} strokeWidth={4} opacity={0.6} />
      <circle cx={132} cy={74} r={8} fill={C.coral} {...S} strokeWidth={3} />
    </g>
  ),

  chip: () => (
    <g>
      <rect x={56} y={56} width={88} height={88} rx={14} fill={C.blue} {...S} />
      <rect x={76} y={76} width={48} height={48} rx={6} fill={C.sky} {...S} strokeWidth={4} />
      {[68, 88, 108, 128].map((v) => (
        <g key={v}>
          <path d={`M${v} 56 V30`} {...S} />
          <path d={`M${v} 144 V170`} {...S} />
          <path d={`M56 ${v} H30`} {...S} />
          <path d={`M144 ${v} H170`} {...S} />
        </g>
      ))}
      <circle cx={100} cy={100} r={7} fill={C.navy} />
    </g>
  ),

  lock: () => (
    <g>
      <path d="M74 88 V70 a26 26 0 0 1 52 0 V88" fill="none" {...S} strokeWidth={8} />
      <rect x={56} y={86} width={88} height={74} rx={14} fill={C.yellow} {...S} />
      <circle cx={100} cy={116} r={8} fill={C.navy} />
      <path d="M100 122 V138" stroke={C.navy} strokeWidth={7} strokeLinecap="round" />
    </g>
  ),

  chat: () => (
    <g>
      <path d="M34 62 a18 18 0 0 1 18 -18 H148 a18 18 0 0 1 18 18 V122 a18 18 0 0 1 -18 18 H86 L58 166 V140 H52 a18 18 0 0 1 -18 -18 Z" fill={C.paper} {...S} />
      <circle cx={78} cy={94} r={6} fill={C.navy} />
      <circle cx={100} cy={94} r={6} fill={C.navy} />
      <circle cx={122} cy={94} r={6} fill={C.navy} />
    </g>
  ),

  comment: () => (
    <g>
      <path d="M30 58 a20 20 0 0 1 20 -20 H150 a20 20 0 0 1 20 20 V116 a20 20 0 0 1 -20 20 H92 L60 164 V136 H50 a20 20 0 0 1 -20 -20 Z" fill={C.yellow} {...S} />
      <circle cx={76} cy={86} r={7} fill={C.navy} />
      <circle cx={100} cy={86} r={7} fill={C.navy} />
      <circle cx={124} cy={86} r={7} fill={C.navy} />
    </g>
  ),

  cloud: () => (
    <g>
      <path
        d="M56 142 C30 142 26 108 50 100 C50 70 88 58 106 78 C122 54 162 62 164 94 C190 98 192 142 164 142 Z"
        fill={C.paper}
        {...S}
      />
    </g>
  ),

  clock: () => (
    <g>
      <circle cx={100} cy={102} r={62} fill={C.paper} {...S} />
      {Array.from({ length: 12 }).map((_, i) => {
        const a = (i / 12) * Math.PI * 2;
        const x1 = 100 + Math.cos(a) * 50;
        const y1 = 102 + Math.sin(a) * 50;
        const x2 = 100 + Math.cos(a) * 56;
        const y2 = 102 + Math.sin(a) * 56;
        return <path key={i} d={`M${x1.toFixed(1)} ${y1.toFixed(1)} L${x2.toFixed(1)} ${y2.toFixed(1)}`} stroke={C.navy} strokeWidth={3} />;
      })}
      <path d="M100 102 V66" stroke={C.navy} strokeWidth={6} strokeLinecap="round" />
      <path d="M100 102 L128 118" stroke={C.coral} strokeWidth={6} strokeLinecap="round" />
      <circle cx={100} cy={102} r={7} fill={C.navy} />
    </g>
  ),

  mountain: () => (
    <g>
      <circle cx={158} cy={40} r={22} fill={C.yellow} {...S} strokeWidth={4} />
      <path d="M12 156 L68 52 L124 156 Z" fill={C.periwinkle} {...S} />
      <path d="M68 52 L88 88 L74 82 L62 92 L52 84 Z" fill={C.paper} stroke={C.navy} strokeWidth={3} strokeLinejoin="round" />
      <path d="M74 156 L130 44 L186 156 Z" fill={C.blue} {...S} />
      <path d="M130 44 L150 80 L136 74 L124 84 L113 76 Z" fill={C.paper} stroke={C.navy} strokeWidth={3} strokeLinejoin="round" />
      <path d="M6 156 H194" {...S} />
      <path d="M32 156 v-14 M40 156 v-14" {...S} strokeWidth={4} />
    </g>
  ),

  sun: () => (
    <g>
      <circle cx={100} cy={100} r={36} fill={C.yellow} {...S} />
      {Array.from({ length: 8 }).map((_, i) => {
        const a = (i / 8) * Math.PI * 2;
        const x1 = 100 + Math.cos(a) * 52;
        const y1 = 100 + Math.sin(a) * 52;
        const x2 = 100 + Math.cos(a) * 68;
        const y2 = 100 + Math.sin(a) * 68;
        return <path key={i} d={`M${x1.toFixed(1)} ${y1.toFixed(1)} L${x2.toFixed(1)} ${y2.toFixed(1)}`} stroke={C.coral} strokeWidth={6} strokeLinecap="round" />;
      })}
    </g>
  ),

  tree: () => (
    <g>
      <rect x={94} y={130} width={12} height={40} fill={C.navy} />
      <path d="M100 34 L146 106 H54 Z" fill={C.teal} {...S} />
      <path d="M100 66 L156 142 H44 Z" fill={C.teal} {...S} />
      <path d="M32 174 H168" {...S} />
    </g>
  ),

  "ball-fall": () => (
    <g>
      <path d="M34 128 H132 V112 H34 Z" fill={C.paper} {...S} strokeWidth={4} />
      <path d="M46 128 V172 M120 128 V172" {...S} strokeWidth={5} />
      <path d="M46 172 H120" {...S} strokeWidth={5} />
      <path d="M132 112 C150 96 160 118 168 138" fill="none" stroke={C.blue} strokeWidth={6} strokeLinecap="round" strokeDasharray="2 12" />
      <circle cx={170} cy={150} r={15} fill={C.coral} {...S} strokeWidth={4} />
      <circle cx={165} cy={145} r={4} fill={C.paper} opacity={0.8} />
      <path d="M24 172 H180" {...S} strokeWidth={4} opacity={0.5} />
    </g>
  ),

  database: () => (
    <g>
      <ellipse cx={100} cy={54} rx={52} ry={18} fill={C.sky} {...S} />
      <path d="M48 54 V146 C48 156 71 164 100 164 C129 164 152 156 152 146 V54" fill={C.blue} {...S} />
      <path d="M48 88 C48 98 71 106 100 106 C129 106 152 98 152 88" fill="none" {...S} strokeWidth={4} />
      <path d="M48 120 C48 130 71 138 100 138 C129 138 152 130 152 120" fill="none" stroke={C.navy} strokeWidth={4} opacity={0.55} />
      <circle cx={100} cy={54} r={6} fill={C.yellow} {...S} strokeWidth={3} />
    </g>
  ),

  document: () => (
    <g>
      <path d="M56 30 H124 L152 58 V170 H56 Z" fill={C.paper} {...S} />
      <path d="M124 30 V58 H152" fill={C.sky} {...S} strokeWidth={4} />
      <path d="M76 82 H132 M76 104 H132 M76 126 H116" stroke={C.navy} strokeWidth={5} strokeLinecap="round" opacity={0.65} />
      <path d="M76 150 H108" stroke={C.coral} strokeWidth={6} strokeLinecap="round" />
    </g>
  ),

  play: () => (
    <g>
      <rect x={28} y={48} width={144} height={104} rx={24} fill={C.blue} {...S} />
      <path d="M88 76 L128 100 L88 124 Z" fill={C.paper} stroke={C.navy} strokeWidth={4} strokeLinejoin="round" />
    </g>
  ),

  spark: () => (
    <g>
      <path d="M100 22 L118 82 L178 100 L118 118 L100 178 L82 118 L22 100 L82 82 Z" fill={C.yellow} {...S} />
      <circle cx={100} cy={100} r={12} fill={C.coral} {...S} strokeWidth={4} />
    </g>
  ),

  "world-grid": () => (
    <g>
      <defs>
        <clipPath id="wg">
          <circle cx={100} cy={100} r={62} />
        </clipPath>
      </defs>
      <circle cx={100} cy={100} r={62} fill={C.sky} {...S} />
      <g clipPath="url(#wg)" stroke={C.blue} strokeWidth={3} opacity={0.9}>
        <path d="M38 76 H162 M38 100 H162 M38 124 H162" />
        <path d="M76 38 V162 M100 38 V162 M124 38 V162" />
      </g>
      <circle cx={100} cy={100} r={62} fill="none" {...S} />
      <circle cx={128} cy={82} r={9} fill={C.coral} {...S} strokeWidth={3} />
    </g>
  ),

  cube: () => (
    <g>
      <path d="M100 28 L162 62 L100 96 L38 62 Z" fill={C.sky} {...S} />
      <path d="M38 62 L100 96 V170 L38 136 Z" fill={C.blue} {...S} />
      <path d="M162 62 L100 96 V170 L162 136 Z" fill={C.periwinkle} {...S} />
      <circle cx={100} cy={62} r={7} fill={C.yellow} {...S} strokeWidth={3} />
    </g>
  ),

  graph: () => (
    <g>
      <path d="M40 34 V162 H172" {...S} />
      <rect x={60} y={112} width={20} height={50} fill={C.periwinkle} {...S} strokeWidth={4} />
      <rect x={92} y={86} width={20} height={76} fill={C.blue} {...S} strokeWidth={4} />
      <rect x={124} y={58} width={20} height={104} fill={C.teal} {...S} strokeWidth={4} />
      <path d="M56 96 L92 72 L126 46 L158 30" fill="none" stroke={C.coral} strokeWidth={6} strokeLinecap="round" strokeLinejoin="round" />
      <circle cx={126} cy={46} r={7} fill={C.coral} {...S} strokeWidth={3} />
    </g>
  ),

  check: () => (
    <g>
      <circle cx={100} cy={100} r={54} fill={C.teal} {...S} />
      <path d="M74 102 L92 120 L128 80" fill="none" stroke={C.paper} strokeWidth={10} strokeLinecap="round" strokeLinejoin="round" />
    </g>
  ),

  cross: () => (
    <g>
      <circle cx={100} cy={100} r={54} fill={C.red} {...S} />
      <path d="M78 78 L122 122 M122 78 L78 122" stroke={C.paper} strokeWidth={10} strokeLinecap="round" />
    </g>
  ),
} as const;

export type IllustrationKey = keyof typeof IL;

export const ILLUSTRATION_MAP = IL;

export const Illustration: React.FC<{
  name: string;
  size?: number;
  style?: React.CSSProperties;
}> = ({ name, size = 280, style }) => {
  const Component = (IL as Record<string, React.FC>)[name] ?? IL.spark;
  return (
    <div style={{ width: size, height: size, lineHeight: 0, ...style }}>
      <svg viewBox="0 0 200 200" width={size} height={size} role="img" aria-label={name}>
        <Component />
      </svg>
    </div>
  );
};
