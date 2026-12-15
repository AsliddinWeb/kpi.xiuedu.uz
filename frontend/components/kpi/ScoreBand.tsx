"use client";

import { IconChevronRight, IconCircleCheck, IconClock, IconCornerUpLeft } from "@/components/icons";
import { useTranslations } from "next-intl";
import CountUp from "@/components/ui/CountUp";
import { Card, IconTile, Pill, Progress } from "@/components/ui/kit";
import ScoreRing from "@/components/ui/ScoreRing";
import { fmtDate, fmtScore } from "@/lib/format";
import { CATEGORY_ICON, categoryColor, tone } from "@/lib/tones";
import type { MyKpi } from "@/lib/types";

const GROUP_TONE = { high: "success", medium: "accent", low: "danger" } as const;

/** Chapda umumiy ball halqasi (minimal me'yor chiziqchasi bilan), o'ngda besh yo'nalish: bosilsa pastda bandlari ochiladi. */
export default function ScoreBand({ data, selected, onSelect }: { data: MyKpi; selected: number | null; onSelect: (id: number) => void }) {
  const t = useTranslations("kpi");
  const th = useTranslations("home2");
  const tc = useTranslations("category");
  const pending = data.categories.flatMap((c) => c.indicators.flatMap((i) => i.arizalar)).filter((a) => a.status === "submitted" || (a.status === "verified" && a.room > 0)).length;

  return (
    <Card className="grid gap-x-10 gap-y-6 p-5 sm:p-7 lg:grid-cols-[17rem_1fr] lg:items-center">
      <div className="flex flex-col items-center text-center text-danger">
        <ScoreRing
          size={248}
          stroke={15}
          track="var(--surface-alt)"
          mark={data.minimal_score}
          parts={data.categories.map((c) => ({ key: c.id, label: c.name, value: c.awarded, max: c.max_score, color: categoryColor(c.code) }))}
        >
          <CountUp value={data.total_score} className="text-[3.3rem] font-extrabold leading-none tracking-[-0.05em] text-text-1" />
          <span className="mt-1.5 text-sm text-text-2">{th("ofMax", { max: fmtScore(data.total_max) })}</span>
          {data.performance_group && <span className="mt-2.5"><Pill tone={GROUP_TONE[data.performance_group]}>{t(`group.${data.performance_group}`)}</Pill></span>}
        </ScoreRing>
        {data.minimal_score == null ? (
          <p className="-mt-3 max-w-60 text-[13px] leading-snug text-text-3">{t("minimalNotSet")}</p>
        ) : (
          <p className="-mt-3 max-w-60 text-[13px] leading-snug text-text-2">
            {data.total_score >= data.minimal_score
              ? t("minimalMet", { min: fmtScore(data.minimal_score) })
              : t("minimalLeft", { min: fmtScore(data.minimal_score), left: fmtScore(data.minimal_score - data.total_score) })}
          </p>
        )}
      </div>

      <div className="min-w-0">
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <p className="mr-auto text-base font-bold tracking-tight text-text-1">{t("total", { period: data.period })}</p>
          {data.result_approved && <Pill tone="success" icon={IconCircleCheck}>{t("approved")}</Pill>}
          {pending > 0 && <Pill icon={IconClock}>{t("inProgress", { n: pending })}</Pill>}
          {data.deadline && <Pill>{t("deadline", { date: fmtDate(data.deadline) })}</Pill>}
        </div>
        <div role="tablist" aria-orientation="vertical" aria-label={t("directions")} className="rise-list -mx-2 space-y-1">
          {data.categories.map((c, i) => {
            const active = selected === c.id;
            const returned = c.indicators.flatMap((x) => x.arizalar).filter((a) => a.status === "returned").length;
            return (
              <button
                key={c.id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => onSelect(c.id)}
                style={{ ...tone(categoryColor(c.code)), "--i": i } as React.CSSProperties}
                className={`group flex w-full items-center gap-4 rounded px-3 py-2.5 text-left outline-none transition-[background-color,box-shadow] duration-300 focus-visible:ring-2 focus-visible:ring-tone ${active ? "bg-tone/10" : "hover:bg-surface-alt"}`}
              >
                <IconTile icon={CATEGORY_ICON[c.code ?? "methodical"]} size={42} />
                <span className="min-w-0 flex-1">
                  <span className={`block text-sm font-semibold leading-snug ${active ? "text-tone" : "text-text-1"}`}>{c.code ? tc(c.code) : c.name}</span>
                  {returned > 0 && <span className="mt-1.5 block"><Pill tone="danger" icon={IconCornerUpLeft}>{t("toFix", { n: returned })}</Pill></span>}
                  <Progress value={c.awarded} max={c.max_score} tone="tone" className="mt-2 h-2" />
                </span>
                <span className="w-20 shrink-0 text-right">
                  <b className="text-lg font-extrabold tracking-tight text-text-1">{fmtScore(c.awarded)}</b>
                  <span className="text-[13px] text-text-3"> / {fmtScore(c.max_score)}</span>
                </span>
                <IconChevronRight size={15} className={`shrink-0 transition-[transform,color] duration-300 ${active ? "rotate-90 text-tone" : "text-text-3 group-hover:translate-x-0.5"}`} />
              </button>
            );
          })}
        </div>
      </div>
    </Card>
  );
}
