import { fmtScore } from "@/lib/format";
import { Progress, type Tone } from "./kit";

/** Nomlar uzun bo'lgani uchun diagramma emas, yozuvli ustunchalar ro'yxati. */
export default function BarList({ rows, max, tone = "accent" }: { rows: { key: string | number; name: string; value: number | null; hint?: string }[]; max?: number; tone?: Tone }) {
  const top = max ?? Math.max(1, ...rows.map((r) => r.value ?? 0));
  return (
    <ul className="space-y-3.5">
      {rows.map((r) => (
        <li key={r.key}>
          <div className="mb-1.5 flex items-baseline justify-between gap-3 text-sm">
            <span className="min-w-0 text-text-1">{r.name}{r.hint && <span className="ml-2 text-xs text-text-3">{r.hint}</span>}</span>
            <b className="shrink-0 tabular-nums text-text-1">{fmtScore(r.value)}</b>
          </div>
          <Progress value={r.value ?? 0} max={top} tone={tone} className="h-2" />
        </li>
      ))}
    </ul>
  );
}
