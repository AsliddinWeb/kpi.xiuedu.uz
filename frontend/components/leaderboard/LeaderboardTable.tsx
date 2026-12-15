"use client";

import { IconTrophyOff } from "@/components/icons";
import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import Segmented from "@/components/ui/Segmented";
import CountUp from "@/components/ui/CountUp";
import { Avatar, Card, EmptyState, inputClass, Pill, Progress } from "@/components/ui/kit";
import type { LeaderboardRow } from "@/lib/dashboard";
import { fmtScore } from "@/lib/format";
import type { TemplateSummary } from "@/lib/types";

export default function LeaderboardTable({
  templates,
  selected,
  rows,
  currentUserId,
}: {
  templates: TemplateSummary[];
  selected: TemplateSummary;
  rows: LeaderboardRow[];
  currentUserId: number;
}) {
  const t = useTranslations("leaderboard");
  const tt = useTranslations("track");
  const router = useRouter();
  const go = (template?: TemplateSummary) => template && router.push(`/dashboard/leaderboard?template=${template.id}`, { scroll: false });

  const years = [...new Set(templates.map((x) => x.academic_year))];
  const tracks = templates.filter((x) => x.academic_year === selected.academic_year);
  const own = rows.findIndex((r) => r.user_id === currentUserId);

  const podium = rows.slice(0, 3).filter((r) => r.total_score > 0);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-3">
        <Segmented label={t("table")} value={String(selected.id)} onChange={(id) => go(tracks.find((x) => String(x.id) === id))} items={tracks.map((x) => ({ value: String(x.id), label: x.track ? tt(x.track) : x.name }))} />
        {years.length > 1 && (
          <select
            aria-label={t("period")}
            value={selected.academic_year}
            onChange={(e) => {
              const list = templates.filter((x) => x.academic_year === e.target.value);
              go(list.find((x) => x.track === selected.track) ?? list[0]);
            }}
            className={`${inputClass} !w-auto`}
          >
            {years.map((y) => <option key={y}>{y}</option>)}
          </select>
        )}
        {own >= 0 && <p className="text-sm text-text-2">{t("yourRank", { rank: own + 1, total: rows.length })}</p>}
      </div>

      {podium.length > 1 && <Podium key={selected.id} rows={podium} />}

      <Card className="overflow-hidden">
        {rows.length === 0 ? (
          <EmptyState icon={IconTrophyOff} title={t("noResults")} />
        ) : (
          <ol className="rise-list p-2">
            {rows.map((row, i) => {
              const mine = row.user_id === currentUserId;
              return (
                <li key={row.user_id} style={{ "--i": Math.min(i, 10) } as React.CSSProperties} className={`flex items-center gap-x-3 rounded px-2 sm:gap-x-4 sm:px-3 py-3 transition-colors ${mine ? "bg-accent-soft" : "hover:bg-surface-alt"}`}>
                  <span className={`w-6 shrink-0 text-center sm:w-8 text-base font-extrabold ${mine ? "text-accent" : "text-text-3"}`}>{i + 1}</span>
                  <Avatar name={row.full_name} size={42} />
                  <span className="min-w-0 flex-1">
                    <span className="flex flex-wrap items-center gap-x-2 gap-y-1 text-[15px] font-semibold text-text-1">{row.full_name}{mine && <Pill tone="accent">{t("you")}</Pill>}</span>
                    <span className="text-[13px] text-text-2">{[row.position_title, row.department_name].filter(Boolean).join(", ")}</span>
                  </span>
                  <Progress value={row.total_score} max={row.template_max_score} className="hidden h-2 w-44 sm:block" />
                  <span className="shrink-0 text-right text-sm text-text-3 sm:w-24"><b className="text-lg font-extrabold tracking-tight text-text-1">{fmtScore(row.total_score)}</b><span className="hidden sm:inline"> / {fmtScore(row.template_max_score)}</span></span>
                </li>
              );
            })}
          </ol>
        )}
      </Card>
    </div>
  );
}

const PLACES = [
  { height: 144, color: "#f2c56b", order: "order-2" },
  { height: 116, color: "#c3c9da", order: "order-1" },
  { height: 94, color: "#d79a74", order: "order-3" },
];

/** Birinchi uch o'rin: ustunlar balandligi o'ringa qarab, pastdan ko'tariladi. */
function Podium({ rows }: { rows: LeaderboardRow[] }) {
  return (
    <section className="ink-panel dark flex items-end justify-center gap-3 rounded-xl px-4 pt-8 shadow-lift sm:gap-6">
      {rows.map((row, i) => {
        const { height, color, order } = PLACES[i];
        return (
          <div key={row.user_id} className={`flex w-full min-w-0 max-w-56 flex-col items-center text-center ${order}`}>
            <span className="relative rounded-[24px] p-1" style={{ boxShadow: `0 0 0 2px ${color}` }}>
              <Avatar name={row.full_name} size={i === 0 ? 76 : 62} />
            </span>
            <p className="mt-3 line-clamp-2 text-sm font-semibold leading-snug text-white">{row.full_name}</p>
            <p className="mb-3 mt-0.5 hidden w-full truncate text-xs text-white/65 sm:block">{row.position_title}</p>
            <div className="grow-y flex w-full flex-col items-center rounded-t-lg pt-4" style={{ height, background: `linear-gradient(180deg, color-mix(in oklab, ${color} 34%, transparent), transparent)`, borderTop: `2px solid ${color}`, animationDelay: `${(2 - i) * 120}ms` }}>
              <CountUp value={row.total_score} className="text-3xl font-extrabold leading-none tracking-[-0.04em] text-white" />
              <span className="mt-2 text-sm font-bold" style={{ color }}>{i + 1}</span>
            </div>
          </div>
        );
      })}
    </section>
  );
}
