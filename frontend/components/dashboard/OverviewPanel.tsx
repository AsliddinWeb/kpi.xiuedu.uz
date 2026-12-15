import { useTranslations } from "next-intl";
import Link from "next/link";
import { IconAlertTriangle, IconPulse, IconScale, IconTrend, IconUmbrella, IconUsers } from "@/components/icons";
import { Card, IconTile, Notice } from "@/components/ui/kit";
import ScoreRing from "@/components/ui/ScoreRing";
import { CATEGORY_ICON, categoryColor } from "@/lib/tones";
import type { Overview } from "@/lib/types";
import StatCard from "./StatCard";

const STAGES = [
  ["submitted", "bg-accent"],
  ["verified", "bg-warning"],
  ["scored", "bg-success"],
  ["returned", "bg-danger"],
] as const;
const GROUPS = [
  ["high", "var(--success)"],
  ["medium", "var(--accent)"],
  ["low", "var(--danger)"],
] as const;

/** Rahbariyat, sifat bo'limi va administrator uchun: hujjatlar qaysi bosqichda turibdi. */
export default function OverviewPanel({ data, isAdmin }: { data: Overview; isAdmin: boolean }) {
  const t = useTranslations("home2");
  const tc = useTranslations("category");
  const ts = useTranslations("status");
  const tk = useTranslations("kpi");
  const largest = Math.max(1, ...data.pipeline.map((p) => p.submitted + p.verified + p.scored + p.returned));
  const graded = data.groups.high + data.groups.medium + data.groups.low;

  return (
    <div className="space-y-5">
      {data.unassigned_categories.length > 0 && (
        <Notice tone="danger" icon={IconAlertTriangle} action={isAdmin && <Link href="/dashboard/templates" className="shrink-0 font-semibold text-accent hover:underline">{t("assign")}</Link>}>
          {t("unassigned", { list: data.unassigned_categories.map((c) => tc(c)).join(", ") })}
        </Notice>
      )}
      {data.sync_errors > 0 && isAdmin && (
        <Notice tone="warning" icon={IconAlertTriangle} action={<Link href="/dashboard/employees" className="shrink-0 font-semibold text-accent hover:underline">{t("view")}</Link>}>
          {t("syncErrors", { n: data.sync_errors })}
        </Notice>
      )}

      <div className="rise-list grid grid-cols-2 gap-4 xl:grid-cols-4">
        <StatCard icon={IconUsers} title={t("teachers")} value={data.teachers_titled + data.teachers_untitled} hint={t("teachersHint", { titled: data.teachers_titled, untitled: data.teachers_untitled })} />
        <StatCard icon={IconTrend} color="var(--c-science)" title={t("average")} value={data.average_score ?? "–"} hint={t("period", { period: data.period })} />
        <StatCard icon={IconScale} color="var(--c-social)" title={t("plans")} value={data.active_correction_plans} href="/dashboard/governance" />
        <StatCard icon={IconUmbrella} color="var(--c-leadership)" title={t("force")} value={data.active_force_majeure} href="/dashboard/governance" />
      </div>

      <div className="grid items-start gap-5 xl:grid-cols-[2fr_1fr]">
        <Card className="p-6">
          <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
            <h2 className="flex items-center gap-2 text-base font-bold tracking-tight text-text-1"><IconPulse size={21} className="text-accent" />{t("pipeline")}</h2>
            <ul className="flex flex-wrap gap-x-4 gap-y-1">
              {STAGES.map(([key, color]) => (
                <li key={key} className="flex items-center gap-1.5 text-xs font-medium text-text-2"><span className={`h-2.5 w-2.5 rounded-full ${color}`} />{ts(key)}</li>
              ))}
            </ul>
          </div>
          <ul className="mt-6 space-y-5">
            {data.pipeline.map((row, i) => {
              const sum = row.submitted + row.verified + row.scored + row.returned;
              return (
                <li key={row.category_code} className="group flex items-center gap-4">
                  <IconTile icon={CATEGORY_ICON[row.category_code]} color={categoryColor(row.category_code)} size={44} />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-baseline justify-between gap-3 text-sm">
                      <span className="font-semibold text-text-1">{tc(row.category_code)}</span>
                      <span className="shrink-0 text-text-2">{t("docs", { n: sum })}</span>
                    </div>
                    <div className="mt-2 h-3 rounded-full bg-surface-alt">
                      <div className="grow-x flex h-full gap-0.5 overflow-hidden rounded-full" style={{ width: `${(sum / largest) * 100}%`, animationDelay: `${i * 90}ms` }}>
                        {STAGES.map(([key, color]) =>
                          row[key] > 0 ? <span key={key} title={`${ts(key)}: ${row[key]}`} className={`${color} transition-[flex-grow] duration-700`} style={{ flexGrow: row[key], flexBasis: 0 }} /> : null,
                        )}
                      </div>
                    </div>
                  </div>
                </li>
              );
            })}
          </ul>
        </Card>

        <Card className="p-6">
          <h2 className="text-base font-bold tracking-tight text-text-1">{t("groups")}</h2>
          {graded === 0 ? (
            <div className="mt-4 flex items-start gap-4">
              <IconTile icon={IconTrend} color="var(--c-leadership)" />
              <p className="text-sm leading-relaxed text-text-2">{t("noGroups")}</p>
            </div>
          ) : (
            <div className="mt-4 flex flex-wrap items-center justify-center gap-6 xl:flex-col">
              <ScoreRing size={168} stroke={16} track="var(--surface-alt)" parts={GROUPS.filter(([k]) => data.groups[k] > 0).map(([key, color]) => ({ key, label: tk(`group.${key}`), value: data.groups[key], max: data.groups[key], color }))}>
                <b className="text-3xl font-extrabold tracking-tight text-text-1">{graded}</b>
                <span className="text-xs text-text-2">{t("teachers")}</span>
              </ScoreRing>
              <ul className="w-full min-w-44 flex-1 space-y-2.5">
                {GROUPS.map(([key, color]) => (
                  <li key={key} className="flex items-center gap-2.5 text-sm text-text-2">
                    <span className="h-2.5 w-2.5 rounded-full" style={{ background: color }} />{tk(`group.${key}`)}
                    <b className="ml-auto text-text-1">{data.groups[key]}</b>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
