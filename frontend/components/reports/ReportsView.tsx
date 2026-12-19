"use client";

import { IconBuilding, IconCheck, IconCoins, IconDownload, IconFileSpreadsheet, IconFileText, IconFileTypePdf, IconLoader2, IconSearch, IconUsers } from "@/components/icons";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import BarList from "@/components/ui/BarList";
import Button from "@/components/ui/Button";
import CommentDialog from "@/components/ui/CommentDialog";
import ConfirmDialog from "@/components/ui/ConfirmDialog";
import { Avatar, Card, EmptyState, inputClass, Notice, PageHeader, Pill, Progress } from "@/components/ui/kit";
import Segmented from "@/components/ui/Segmented";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/client";
import type { DepartmentComparisonRow } from "@/lib/dashboard";
import type { PayrollExport } from "@/lib/exports";
import { fmtDate, fmtDateTime, fmtScore } from "@/lib/format";
import type { LeaderSlot } from "@/lib/types";
import { plain } from "@/lib/search";

export type ResultRow = { id: number; user_id: number; full_name: string; department: string | null; total_score: number; status: "computed" | "approved"; approval_comment: string | null; unfinished: number; missing_leaders: LeaderSlot[] };
export type BonusRow = { user_id: number; full_name: string; email: string; bonus_fund: number | null; final_kpi_percent: number; bonus_amount: number | null };
export type BonusStatus = { period: string; approved: boolean; approved_at: string | null };

type Tab = "results" | "departments" | "bonuses" | "exports";
const money = (n: number | null) => (n == null ? "–" : Math.round(n).toLocaleString("ru-RU"));
const EXPORT_TONE = { pending: "warning", completed: "success", failed: "danger" } as const;

export default function ReportsView({
  period,
  years,
  isAdmin,
  approvalFrom,
  results,
  departments,
  bonuses,
  bonusStatus,
  exports: initialExports,
}: {
  period: string;
  years: string[];
  isAdmin: boolean;
  /** Nizom 1.5: tasdiqlash shu kundan ochiladi; null - allaqachon ochiq. */
  approvalFrom: string | null;
  results: ResultRow[];
  departments: DepartmentComparisonRow[];
  bonuses: BonusRow[];
  bonusStatus: BonusStatus | null;
  exports: PayrollExport[];
}) {
  const t = useTranslations("reports");
  const ts = useTranslations("slot");
  const toast = useToast();
  const router = useRouter();
  const [tab, setTab] = useState<Tab>("results");
  const [query, setQuery] = useState("");
  const [approving, setApproving] = useState<ResultRow[] | null>(null);
  const [confirmBonus, setConfirmBonus] = useState(false);
  const [exportsList, setExportsList] = useState(initialExports);
  const [busy, setBusy] = useState(false);

  // Fayl fonda tayyorlanadi: tayyor bo'lguncha holatini so'rab turamiz.
  const waiting = exportsList.some((e) => e.status === "pending");
  useEffect(() => {
    if (!waiting) return;
    const timer = setInterval(() => void api<PayrollExport[]>("/exports").then(setExportsList).catch(() => {}), 2000);
    return () => clearInterval(timer);
  }, [waiting]);

  async function act(action: () => Promise<unknown>, message: string) {
    setBusy(true);
    try {
      await action();
      toast.ok(message);
      router.refresh();
    } catch (error) {
      toast.fail(error);
    }
    setBusy(false);
  }

  const needle = plain(query);
  const shown = results.filter((r) => !needle || plain(`${r.full_name} ${r.department ?? ""}`).includes(needle));
  const open = approvalFrom ? [] : results.filter((r) => r.status === "computed" && r.unfinished === 0 && r.missing_leaders.length === 0);
  const bonusSum = bonuses.reduce((sum, r) => sum + (r.bonus_amount ?? 0), 0);

  return (
    <div>
      <PageHeader title={t("heading")} hint={t("hint")}>
        <Link href="/dashboard/council-report" className="inline-flex h-11 items-center gap-1.5 rounded-sm bg-surface px-4 text-sm font-semibold text-text-1 shadow-sm transition hover:bg-surface-alt hover:shadow-soft active:scale-[0.97]"><IconFileTypePdf size={18} />{t("councilButton")}</Link>
        <select aria-label={t("period")} value={period} onChange={(e) => router.push(`/dashboard/reports?period=${e.target.value}`)} className={`${inputClass} !w-auto`}>{years.map((y) => <option key={y}>{y}</option>)}</select>
      </PageHeader>
      <div className="mb-4">
        <Segmented
          label={t("heading")}
          value={tab}
          onChange={setTab}
          items={[
            { value: "results", label: t("tabs.results"), count: open.length },
            { value: "departments", label: t("tabs.departments") },
            { value: "bonuses", label: t("tabs.bonuses") },
            { value: "exports", label: t("tabs.exports") },
          ]}
        />
      </div>

      {tab === "results" && (
        <div className="space-y-4">
          <Notice icon={IconCheck}><b className="mb-1 block">{t("resultsWhat")}</b>{t("resultsRule")}{approvalFrom && <b className="mt-1 block">{t("approvalFrom", { date: fmtDate(approvalFrom) })}</b>}</Notice>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <label className="relative w-full sm:max-w-xs">
              <span className="sr-only">{t("search")}</span>
              <IconSearch size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-text-3" />
              <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder={t("search")} className={`${inputClass} pl-9`} />
            </label>
            {isAdmin && open.length > 1 && <Button tone="outline" icon={IconCheck} onClick={() => setApproving(open)}>{t("approveAll", { n: open.length })}</Button>}
          </div>
          <Card>
            {shown.length === 0 ? (
              <EmptyState icon={IconUsers} title={t("noResults")} />
            ) : (
              <ul className="divide-y divide-border">
                {shown.map((r) => (
                  <li key={r.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 px-5 py-3.5">
                    <Avatar name={r.full_name} size={42} />
                    <span className="min-w-0 flex-1 basis-52"><b className="block text-[15px] font-semibold text-text-1">{r.full_name}</b><span className="text-xs text-text-2">{[r.department, r.approval_comment].filter(Boolean).join(", ")}</span></span>
                    <Progress value={r.total_score} max={110} className="hidden h-2 w-40 md:block" />
                    <b className="ml-auto w-16 text-right text-lg font-extrabold tracking-tight text-text-1">{fmtScore(r.total_score)}</b>
                    <span className="flex justify-end sm:w-56">{r.status === "approved" ? <Pill tone="success" icon={IconCheck}>{t("approved")}</Pill> : r.unfinished > 0 ? <Pill tone="warning">{t("unfinished", { n: r.unfinished })}</Pill> : !approvalFrom && r.missing_leaders.length > 0 ? <span title={r.missing_leaders.map((s) => ts(s)).join(", ")}><Pill tone="warning">{t("waitsLeaders", { n: r.missing_leaders.length })}</Pill></span> : isAdmin && !approvalFrom ? <Button size="sm" tone="outline" onClick={() => setApproving([r])}>{t("approve")}</Button> : <Pill>{t("computed")}</Pill>}</span>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      )}

      {tab === "departments" && (
        <Card className="p-5">
          {departments.length === 0 ? (
            <EmptyState icon={IconBuilding} title={t("noDepartments")} />
          ) : (
            <BarList max={110} rows={[...departments].filter((d) => d.employee_count > 0).sort((a, b) => (b.average_score ?? -1) - (a.average_score ?? -1)).map((d) => ({ key: d.department_id, name: d.department_name, value: d.average_score, hint: t("people", { n: d.employee_count }) }))} />
          )}
        </Card>
      )}

      {tab === "bonuses" && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-3">
            <Pill tone={bonusStatus?.approved ? "success" : "warning"}>{t(bonusStatus?.approved ? "bonusApproved" : "bonusNotApproved")}</Pill>
            <p className="text-sm text-text-2">{t("bonusTotal", { sum: money(bonusSum) })}</p>
            {isAdmin && !bonusStatus?.approved && bonuses.length > 0 && (
              <Button className="ml-auto" disabled={bonusSum === 0} icon={IconCheck} onClick={() => setConfirmBonus(true)}>{t("approveBonus")}</Button>
            )}
          </div>
          {!bonusStatus?.approved && bonuses.length > 0 && bonusSum === 0 && <Notice tone="warning" icon={IconCoins}>{t("bonusZero")}</Notice>}
          <Card className="overflow-x-auto">
            {bonuses.length === 0 ? (
              <EmptyState icon={IconCoins} title={t("noBonusRows")} hint={t("noBonusHint")} />
            ) : (
              <table className="w-full min-w-[34rem] text-left text-sm">
                <thead className="border-b border-border text-xs text-text-2">
                  <tr><th className="px-5 py-3 font-medium">{t("employee")}</th><th className="px-5 py-3 text-right font-medium">{t("score")}</th><th className="px-5 py-3 text-right font-medium">{t("fund")}</th><th className="px-5 py-3 text-right font-medium">{t("bonusAmount")}</th></tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {bonuses.map((r) => (
                    <tr key={r.user_id}><td className="px-5 py-3 text-text-1">{r.full_name}</td><td className="px-5 py-3 text-right tabular-nums">{fmtScore(r.final_kpi_percent)}</td><td className="px-5 py-3 text-right tabular-nums text-text-2">{money(r.bonus_fund)}</td><td className="px-5 py-3 text-right font-semibold tabular-nums text-text-1">{money(r.bonus_amount)}</td></tr>
                  ))}
                </tbody>
              </table>
            )}
          </Card>
        </div>
      )}

      {tab === "exports" && (
        <div className="space-y-4">
          {isAdmin && (
            <div className="flex flex-wrap gap-2">
              {(["xlsx", "pdf"] as const).map((format) => (
                <Button key={format} tone="outline" busy={busy} disabled={!bonusStatus?.approved} icon={format === "pdf" ? IconFileText : IconFileSpreadsheet} onClick={() => act(async () => { await api("/exports", { method: "POST", json: { period, format } }); setExportsList(await api<PayrollExport[]>("/exports")); }, t("exportStarted"))}>{t("exportAs", { format: format.toUpperCase() })}</Button>
              ))}
            </div>
          )}
          {isAdmin && !bonusStatus?.approved && <Notice icon={IconCoins}>{t("exportLocked")}</Notice>}
          <Card>
            {exportsList.length === 0 ? (
              <EmptyState icon={IconFileSpreadsheet} title={t("noExports")} hint={t("exportHint")} />
            ) : (
              <ul className="divide-y divide-border">
                {exportsList.map((e) => (
                  <li key={e.id} className="flex flex-wrap items-center gap-3 px-5 py-3 text-sm">
                    <b className="text-text-1">{e.period}</b>
                    <span className="text-text-2">{e.format.toUpperCase()}</span>
                    <span className="flex-1 text-xs text-text-3">{e.generated_at && fmtDateTime(e.generated_at)}</span>
                    {e.status === "completed" ? (
                      <a href={`/api/v1/exports/${e.id}/download`} className="flex items-center gap-1.5 font-semibold text-accent hover:underline"><IconDownload size={16} />{t("download")}</a>
                    ) : (
                      <Pill tone={EXPORT_TONE[e.status]} icon={e.status === "pending" ? IconLoader2 : undefined}>{t(`exportStatus.${e.status}`)}</Pill>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      )}

      {confirmBonus && (
        <ConfirmDialog
          title={t("approveBonusTitle", { period })}
          text={<>{t("approveBonusText", { n: bonuses.filter((b) => b.bonus_amount).length, sum: money(bonusSum) })}{results.some((r) => r.status !== "approved") && <b className="mt-2 block text-warning">{t("approveBonusWarn", { n: results.filter((r) => r.status !== "approved").length })}</b>}</>}
          label={t("approveBonus")}
          tone="success"
          onConfirm={async () => {
            await api("/bonuses/approve", { method: "POST", json: { period } });
            toast.ok(t("bonusApproved"));
            router.refresh();
          }}
          onClose={() => setConfirmBonus(false)}
        />
      )}
      {approving && (
        <CommentDialog
          title={approving.length === 1 ? t("approveOne", { name: approving[0].full_name }) : t("approveAll", { n: approving.length })}
          intro={t("approveHint")}
          label={t("comment")}
          submitLabel={t("approve")}
          tone="success"
          icon={IconCheck}
          onClose={() => setApproving(null)}
          onSubmit={async (comment) => {
            // Birma-bir: bittasi rad etilsa (masalan, o'z natijasi) qolganlari baribir tasdiqlanadi va xabar ko'rsatiladi.
            let failure: unknown = null;
            for (const r of approving) await api(`/kpi-results/${r.id}/approve`, { method: "PATCH", json: { comment } }).catch((error) => (failure = error));
            router.refresh();
            if (failure) throw failure;
            toast.ok(t("approvedToast"));
          }}
        />
      )}
    </div>
  );
}
