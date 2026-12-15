import type { ReactNode } from "react";

export type RingPart = { key: string | number; label: string; value: number; max: number; color: string };

/** Logotipdagi yarim oy halqasi: har bir yo'nalish o'z maksimal baliga mos yoyni egallaydi va to'plagan qismi to'ladi. */
export default function ScoreRing({
  parts,
  mark,
  size = 220,
  stroke = 14,
  track = "rgba(255,255,255,0.12)",
  children,
}: {
  parts: RingPart[];
  /** Minimal me'yor: halqadagi chiziqcha. */
  mark?: number | null;
  size?: number;
  stroke?: number;
  track?: string;
  children: ReactNode;
}) {
  const total = parts.reduce((sum, p) => sum + p.max, 0) || 1;
  const radius = (200 - stroke) / 2;
  const SWEEP = 290;
  const GAP = parts.length > 1 ? 5 : 0;
  const usable = SWEEP - GAP * (parts.length - 1);
  let angle = 125;
  const arcs = parts.map((part) => {
    const sweep = (part.max / total) * usable;
    const start = angle;
    angle += sweep + GAP;
    return { ...part, d: arc(radius, start, start + sweep) };
  });
  const markAngle = mark != null ? 125 + Math.min(1, mark / total) * SWEEP : null;

  return (
    <div className="relative aspect-square max-w-full shrink-0" style={{ width: size }}>
      <svg viewBox="-100 -100 200 200" className="h-full w-full" aria-hidden>
        {arcs.map((a, i) => (
          <g key={a.key} fill="none" strokeWidth={stroke} strokeLinecap="round">
            <path d={a.d} stroke={track} />
            {a.value > 0 && (
              <path d={a.d} pathLength={100} stroke={a.color} className="draw" strokeDasharray={`${Math.min(100, (a.value / a.max) * 100)} 200`} style={{ "--i": i } as React.CSSProperties} />
            )}
          </g>
        ))}
        {markAngle != null && (
          <line {...point(radius - stroke / 2 - 7, markAngle, 1)} {...point(radius - stroke / 2 - 1, markAngle, 2)} stroke="currentColor" strokeWidth={2.5} strokeLinecap="round" opacity={0.85} />
        )}
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center text-center">{children}</div>
    </div>
  );
}

const xy = (r: number, deg: number) => [r * Math.cos((deg * Math.PI) / 180), r * Math.sin((deg * Math.PI) / 180)].map((n) => n.toFixed(2));
function point(r: number, deg: number, n: 1 | 2) {
  const [x, y] = xy(r, deg);
  return { [`x${n}`]: x, [`y${n}`]: y };
}
function arc(r: number, from: number, to: number) {
  const [x1, y1] = xy(r, from);
  const [x2, y2] = xy(r, to);
  return `M${x1} ${y1}A${r} ${r} 0 ${to - from > 180 ? 1 : 0} 1 ${x2} ${y2}`;
}
