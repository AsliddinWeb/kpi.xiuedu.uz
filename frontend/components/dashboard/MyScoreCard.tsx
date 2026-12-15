import { useTranslations } from "next-intl";
import Link from "next/link";
import StatusPill from "@/components/ariza/status";
import { IconChevronRight, IconFileUpload, IconFlag3 } from "@/components/icons";
import CountUp from "@/components/ui/CountUp";
import { Card, IconTile, Progress } from "@/components/ui/kit";
import { fmtDate, fmtScore } from "@/lib/format";
import { CATEGORY_ICON, categoryColor, tone } from "@/lib/tones";
import type { MyKpi } from "@/lib/types";
import type { WorkPlan } from "@/lib/workPlans";

export default function MyScoreCard({ data, plan }: { data: MyKpi; plan: WorkPlan | null }) {
  const t = useTranslations("home2");
  const tc = useTranslations("category");
  const tp = useTranslations("workPlan");
  const recent = data.categories
    .flatMap((c) => c.indicators.flatMap((i) => i.arizalar))
    .sort((a, b) => b.id - a.id)
    .slice(0, 5);

  return (
    <div className="space-y-5">
      <ul className="rise-list grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
        {data.categories.map((c, i) => (
          <li key={c.id} style={{ "--i": i } as React.CSSProperties}>
            <Link href={`/dashboard/my-kpi?category=${c.id}`} style={tone(categoryColor(c.code))} className="group lift flex h-full flex-col rounded-lg bg-surface p-5 shadow-soft">
              <IconTile icon={CATEGORY_ICON[c.code ?? "methodical"]} size={46} />
              <span className="mt-4 flex items-baseline gap-1">
                <CountUp value={c.awarded} className="text-[1.75rem] font-extrabold leading-none tracking-[-0.04em] text-text-1" />
                <span className="text-sm text-text-3">/ {fmtScore(c.max_score)}</span>
              </span>
              <span className="mb-4 mt-1.5 text-sm font-medium leading-snug text-text-2">{c.code ? tc(c.code) : c.name}</span>
              <Progress value={c.awarded} max={c.max_score} tone="tone" className="mt-auto h-2" />
            </Link>
          </li>
        ))}
      </ul>

      <div className="grid items-start gap-5 xl:grid-cols-[3fr_2fr]">
        <Card className="overflow-hidden">
          <h2 className="px-6 pb-2 pt-5 text-base font-bold tracking-tight text-text-1">{t("recent")}</h2>
          {recent.length === 0 ? (
            <div className="flex items-center gap-4 px-6 pb-6 pt-3">
              <IconTile icon={IconFileUpload} />
              <p className="text-sm text-text-2">{t("noRecent")}</p>
            </div>
          ) : (
            <ul className="rise-list px-3 pb-3">
              {recent.map((a, i) => (
                <li key={a.id} style={{ "--i": i } as React.CSSProperties}>
                  <Link href={`/dashboard/my-kpi?ariza=${a.id}`} style={tone(categoryColor(a.category_code))} className="group flex items-center gap-3.5 rounded px-3 py-2.5 transition-colors hover:bg-surface-alt">
                    <IconTile icon={CATEGORY_ICON[a.category_code ?? "methodical"]} size={38} />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-semibold text-text-1">{a.title}</span>
                      <span className="text-xs text-text-3">{fmtDate(a.submitted_at)}</span>
                    </span>
                    <StatusPill ariza={a} />
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Link href="/dashboard/work-plan" style={tone("var(--c-international)")} className="group lift block rounded-lg bg-surface p-6 shadow-soft">
          <span className="flex items-center gap-4">
            <IconTile icon={IconFlag3} size={52} />
            <span className="min-w-0 flex-1">
              <span className="block text-base font-bold tracking-tight text-text-1">{tp("heading")}</span>
              <span className="text-sm text-text-2">{plan ? tp(`status.${plan.status}`) : tp("cardEmpty")}</span>
            </span>
            <IconChevronRight size={17} className="text-text-3 transition-transform duration-300 group-hover:translate-x-1" />
          </span>
          {plan && (
            <span className="mt-5 block space-y-2.5">
              {plan.sections.filter((s) => s.items > 0).map((s) => (
                <span key={s.code} className="flex items-center gap-3 text-sm">
                  <span className="w-40 shrink-0 truncate text-text-2">{tp(`section.${s.code}`)}</span>
                  <Progress value={s.percent} max={100} tone="tone" className="h-2 flex-1" />
                  <b className="w-11 text-right text-text-1">{s.percent}%</b>
                </span>
              ))}
            </span>
          )}
        </Link>
      </div>
    </div>
  );
}
