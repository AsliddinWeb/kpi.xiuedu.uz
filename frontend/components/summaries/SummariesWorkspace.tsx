"use client";

import { IconAlertTriangle, IconCalendarStats, IconChevronDown, IconReportAnalytics } from "@/components/icons";
import { useTranslations } from "next-intl";
import { useState } from "react";
import BarList from "@/components/ui/BarList";
import Button from "@/components/ui/Button";
import { Card, EmptyState, IconTile, inputClass } from "@/components/ui/kit";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/client";
import { fmtDate, fmtScore } from "@/lib/format";
import type { Summary, SummaryType } from "@/lib/summaries";

type Semester = { total_employees_evaluated: number; organization_average_score: number | null; department_averages: { department_id: number; department_name: string; average_score: number; employee_count: number }[] };
type YearEnd = { ranking: { user_id: number; full_name: string; total_score: number | null }[]; work_plan_fulfillment: { under: number; met: number; exceeded: number }; correction_plans_active: number; correction_plans_resolved: number };
type Warning = { flagged_count: number; flagged: { user_id: number; full_name: string; position_title: string; minimal_score: number; current_score: number }[] };

const ENDPOINT = { semester_review: "semester-review", year_end: "year-end", early_warning: "early-warning" };

export default function SummariesWorkspace({ initial, years }: { initial: Summary[]; years: string[] }) {
  const t = useTranslations("summaries");
  const toast = useToast();
  const [summaries, setSummaries] = useState(initial);
  const [period, setPeriod] = useState(years[0] ?? "");
  const [half, setHalf] = useState(1);
  const [open, setOpen] = useState<number | null>(null);
  const [busy, setBusy] = useState<SummaryType | null>(null);

  async function generate(type: SummaryType) {
    setBusy(type);
    const body = type === "year_end" ? { academic_year: period } : type === "semester_review" ? { period, half } : { period };
    try {
      const created = await api<Summary>(`/summaries/${ENDPOINT[type]}`, { method: "POST", json: body });
      setSummaries(await api<Summary[]>("/summaries"));
      setOpen(created.id);
    } catch (error) {
      toast.fail(error);
    }
    setBusy(null);
  }

  const cards = [
    { type: "semester_review", icon: IconCalendarStats, title: t("semesterReview"), hint: t("semesterHint") },
    { type: "year_end", icon: IconReportAnalytics, title: t("yearEnd"), hint: t("yearEndHint") },
    { type: "early_warning", icon: IconAlertTriangle, title: t("earlyWarning"), hint: t("earlyWarningHint") },
  ] as const;

  return (
    <div className="space-y-5">
      <select aria-label={t("period")} value={period} onChange={(e) => setPeriod(e.target.value)} className={`${inputClass} !w-auto`}>{years.map((y) => <option key={y}>{y}</option>)}</select>
      <div className="grid gap-4 lg:grid-cols-3">
        {cards.map(({ type, icon, title, hint }, i) => (
          <Card key={type} className="group flex flex-col p-5">
            <IconTile icon={icon} color={["var(--c-methodical)", "var(--c-science)", "var(--c-leadership)"][i]} size={48} />
            <h2 className="mt-4 text-base font-bold tracking-tight text-text-1">{title}</h2>
            <p className="mb-4 mt-1 flex-1 text-sm text-text-2">{hint}</p>
            <div className="flex flex-wrap gap-2">
              {type === "semester_review" && <select aria-label={t("semesterReview")} value={half} onChange={(e) => setHalf(Number(e.target.value))} className={`${inputClass} !w-auto`}>{[1, 2].map((h) => <option key={h} value={h}>{t("half", { half: h })}</option>)}</select>}
              <Button tone="outline" busy={busy === type} disabled={busy !== null || !period} onClick={() => generate(type)}>{t("generate")}</Button>
            </div>
          </Card>
        ))}
      </div>
      <Card>
        <h2 className="border-b border-border px-5 py-3.5 text-base font-bold tracking-tight text-text-1">{t("history")}</h2>
        {summaries.length === 0 ? (
          <EmptyState icon={IconReportAnalytics} title={t("noSummaries")} />
        ) : (
          <ul className="divide-y divide-border">
            {summaries.map((s) => (
              <li key={s.id}>
                <button type="button" aria-expanded={open === s.id} onClick={() => setOpen(open === s.id ? null : s.id)} className="flex w-full items-center gap-3 px-5 py-3.5 text-left hover:bg-surface-alt/60">
                  <span className="min-w-0 flex-1"><b className="block text-sm text-text-1">{t(`typeLabel.${s.type}`)}, {s.period}{s.half ? `, ${t("half", { half: s.half })}` : ""}</b><span className="text-xs text-text-3">{t("generatedBy", { name: s.generated_by_name })}, {fmtDate(s.generated_at)}</span></span>
                  <IconChevronDown size={18} className={`text-text-3 transition-transform ${open === s.id ? "rotate-180" : ""}`} />
                </button>
                <div className="reveal" data-open={open === s.id}><div><div className="border-t border-border p-5"><Payload summary={s} /></div></div></div>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}

function Figures({ items }: { items: [string, string | number][] }) {
  return (
    <dl className="flex flex-wrap gap-x-10 gap-y-4">
      {items.map(([label, value]) => <div key={label}><dt className="text-xs text-text-2">{label}</dt><dd className="text-xl font-bold tabular-nums text-text-1">{value}</dd></div>)}
    </dl>
  );
}

function Payload({ summary }: { summary: Summary }) {
  const t = useTranslations("summaries");
  if (summary.type === "semester_review") {
    const p = summary.payload as unknown as Semester;
    return (
      <div className="space-y-6">
        <Figures items={[[t("totalEvaluated"), p.total_employees_evaluated], [t("orgAverage"), fmtScore(p.organization_average_score)]]} />
        <BarList max={110} rows={p.department_averages.map((d) => ({ key: d.department_id, name: d.department_name, value: d.average_score }))} />
      </div>
    );
  }
  if (summary.type === "year_end") {
    const p = summary.payload as unknown as YearEnd;
    const plan = p.work_plan_fulfillment;
    return (
      <div className="space-y-6">
        <Figures items={[[t("correctionPlansActive"), p.correction_plans_active], [t("correctionPlansResolved"), p.correction_plans_resolved], [t("workPlanMet"), plan.met], [t("workPlanExceeded"), plan.exceeded], [t("workPlanUnder"), plan.under]]} />
        <div><h3 className="mb-3 text-sm font-semibold text-text-1">{t("topRanking")}</h3><BarList max={110} rows={p.ranking.slice(0, 10).map((r) => ({ key: r.user_id, name: r.full_name, value: r.total_score }))} /></div>
      </div>
    );
  }
  const p = summary.payload as unknown as Warning;
  return (
    <div>
      <p className="text-sm text-text-2">{t("flaggedCount", { count: p.flagged_count })}</p>
      <ul className="mt-3 divide-y divide-border">
        {p.flagged.map((f) => <li key={f.user_id} className="flex justify-between gap-3 py-2.5 text-sm"><span className="text-text-1">{f.full_name}<span className="block text-xs text-text-3">{f.position_title}</span></span><span className="tabular-nums text-danger"><b>{fmtScore(f.current_score)}</b> / {fmtScore(f.minimal_score)}</span></li>)}
      </ul>
    </div>
  );
}
