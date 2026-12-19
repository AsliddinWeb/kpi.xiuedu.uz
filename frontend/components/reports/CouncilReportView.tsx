"use client";

import {
  IconBuildingCommunity,
  IconCalendarStats,
  IconCheck,
  IconDownload,
  IconExternalLink,
  IconFileTypePdf,
  IconLoader2,
  IconPencil,
  IconShieldCheck,
  IconTrash,
  type Icon,
} from "@/components/icons";
import { useTranslations } from "next-intl";
import { useEffect, useMemo, useState, type ReactNode } from "react";
import Button from "@/components/ui/Button";
import ConfirmDialog from "@/components/ui/ConfirmDialog";
import { Card, EmptyState, Field, IconTile, inputClass, PageHeader, Pill } from "@/components/ui/kit";
import Segmented from "@/components/ui/Segmented";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/client";
import type { DepartmentType } from "@/lib/departments";
import { fmtDateTime, fmtScore, fmtSize } from "@/lib/format";

export type CouncilReport = {
  id: number;
  number: string | null;
  status: "pending" | "completed" | "failed";
  period: string;
  title: string;
  filters: Record<string, unknown>;
  summary: { teachers?: number; average_score?: number; documents?: number; faculties?: number; departments?: number };
  created_at: string;
  completed_at: string | null;
  created_by: string | null;
  created_by_id: number;
  pages: number | null;
  size_bytes: number | null;
  sha256: string | null;
  verify_url: string;
  error: string | null;
};
type Dept = { id: number; name: string; department_type: DepartmentType; parent_department_id: number | null };
type Track = "all" | "titled" | "untitled";
type Sort = "score" | "name" | "department";

const SECTIONS = ["summary", "faculties", "departments", "categories", "documents", "top", "employees"] as const;
type Section = (typeof SECTIONS)[number];
const TOP_SIZES = [5, 10, 15, 20, 30];
const STATUS_TONE = { pending: "warning", completed: "success", failed: "danger" } as const;

function descendants(all: Dept[], root: number): Set<number> {
  const ids = new Set([root]);
  for (let grew = true; grew; ) {
    grew = false;
    for (const d of all) if (d.parent_department_id != null && ids.has(d.parent_department_id) && !ids.has(d.id)) (ids.add(d.id), (grew = true));
  }
  return ids;
}

function Step({ icon, title, hint, children }: { icon: Icon; title: string; hint?: string; children: ReactNode }) {
  return (
    <div className="border-t border-border/70 px-5 py-5 first:border-t-0 sm:px-6">
      <div className="mb-4 flex items-center gap-3">
        <IconTile icon={icon} size={36} />
        <div className="min-w-0">
          <h2 className="text-[15px] font-bold text-text-1">{title}</h2>
          {hint && <p className="text-[13px] text-text-3">{hint}</p>}
        </div>
      </div>
      {children}
    </div>
  );
}

export default function CouncilReportView({ years, departments, reports: initial, meId, isAdmin }: { years: string[]; departments: Dept[]; reports: CouncilReport[]; meId: number; isAdmin: boolean }) {
  const t = useTranslations("council");
  const toast = useToast();
  const [reports, setReports] = useState(initial);
  const [period, setPeriod] = useState(years[0]);
  const [facultyId, setFacultyId] = useState("");
  const [departmentId, setDepartmentId] = useState("");
  const [track, setTrack] = useState<Track>("all");
  const [approvedOnly, setApprovedOnly] = useState(false);
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [sections, setSections] = useState<Set<Section>>(new Set(SECTIONS));
  const [topN, setTopN] = useState(10);
  const [sort, setSort] = useState<Sort>("score");
  const [title, setTitle] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [deleting, setDeleting] = useState<CouncilReport | null>(null);

  const faculties = useMemo(() => departments.filter((d) => d.department_type === "faculty").sort((a, b) => a.name.localeCompare(b.name)), [departments]);
  const units = useMemo(() => {
    const inside = facultyId ? descendants(departments, Number(facultyId)) : null;
    return departments.filter((d) => d.department_type !== "faculty" && (!inside || inside.has(d.id))).sort((a, b) => a.name.localeCompare(b.name));
  }, [departments, facultyId]);

  const waiting = reports.some((r) => r.status === "pending");
  useEffect(() => {
    if (!waiting) return;
    const timer = setInterval(() => void api<CouncilReport[]>("/reports/council").then(setReports).catch(() => {}), 2000);
    return () => clearInterval(timer);
  }, [waiting]);

  const datesBad = !!dateFrom && !!dateTo && dateFrom > dateTo;
  const toggle = (s: Section) => setSections((prev) => {
    const next = new Set(prev);
    if (next.has(s)) next.delete(s);
    else next.add(s);
    return next;
  });

  async function generate() {
    setBusy(true);
    try {
      const created = await api<CouncilReport>("/reports/council", {
        method: "POST",
        json: {
          period,
          title: title.trim() || null,
          note: note.trim() || null,
          faculty_id: facultyId ? Number(facultyId) : null,
          department_id: departmentId ? Number(departmentId) : null,
          track,
          approved_only: approvedOnly,
          date_from: dateFrom || null,
          date_to: dateTo || null,
          sections: SECTIONS.filter((s) => sections.has(s)),
          top_n: topN,
          employee_sort: sort,
        },
      });
      setReports((prev) => [created, ...prev]);
      toast.ok(t("started"));
    } catch (error) {
      toast.fail(error);
    }
    setBusy(false);
  }

  function reset() {
    setFacultyId("");
    setDepartmentId("");
    setTrack("all");
    setApprovedOnly(false);
    setDateFrom("");
    setDateTo("");
    setSections(new Set(SECTIONS));
    setTopN(10);
    setSort("score");
  }

  return (
    <div>
      <PageHeader title={t("heading")} hint={t("hint")} />
      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_400px]">
        <Card className="overflow-hidden">
          <Step icon={IconBuildingCommunity} title={t("scope")} hint={t("scopeHint")}>
            <div className="grid gap-4 sm:grid-cols-3">
              <Field label={t("period")}>
                <select value={period} onChange={(e) => setPeriod(e.target.value)} className={inputClass}>{years.map((y) => <option key={y}>{y}</option>)}</select>
              </Field>
              <Field label={t("faculty")}>
                <select value={facultyId} onChange={(e) => { setFacultyId(e.target.value); setDepartmentId(""); }} className={inputClass}>
                  <option value="">{t("allFaculties")}</option>
                  {faculties.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
                </select>
              </Field>
              <Field label={t("department")}>
                <select value={departmentId} onChange={(e) => setDepartmentId(e.target.value)} className={inputClass}>
                  <option value="">{t("allDepartments")}</option>
                  {units.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
                </select>
              </Field>
            </div>
            <div className="mt-4 flex flex-wrap items-center gap-x-6 gap-y-3">
              <Segmented label={t("track")} value={track} onChange={setTrack} items={[{ value: "all", label: t("trackAll") }, { value: "titled", label: t("trackTitled") }, { value: "untitled", label: t("trackUntitled") }]} />
              <label className="flex cursor-pointer items-center gap-2.5 text-sm font-medium text-text-1">
                <input type="checkbox" checked={approvedOnly} onChange={(e) => setApprovedOnly(e.target.checked)} className="size-4 accent-[var(--accent)]" />
                {t("approvedOnly")}
              </label>
            </div>
          </Step>

          <Step icon={IconCalendarStats} title={t("dates")} hint={t("datesHint")}>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label={t("dateFrom")}><input type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} className={inputClass} /></Field>
              <Field label={t("dateTo")} error={datesBad ? t("datesBad") : null}><input type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} className={inputClass} /></Field>
            </div>
          </Step>

          <Step icon={IconFileTypePdf} title={t("sections")} hint={t("sectionsHint")}>
            <div className="flex flex-wrap gap-2">
              {SECTIONS.map((s) => {
                const on = sections.has(s);
                return (
                  <button
                    key={s}
                    type="button"
                    aria-pressed={on}
                    onClick={() => toggle(s)}
                    className={`inline-flex h-9 items-center gap-1.5 rounded-full px-3.5 text-[13px] font-semibold outline-none transition-[background-color,color,box-shadow] duration-200 focus-visible:ring-2 focus-visible:ring-accent active:scale-[0.97] ${on ? "bg-accent-soft text-accent shadow-[inset_0_0_0_1px_color-mix(in_oklab,var(--accent)_35%,transparent)]" : "bg-surface-alt text-text-3 hover:text-text-1"}`}
                  >
                    {on && <IconCheck size={14} />}
                    {t(`section.${s}`)}
                  </button>
                );
              })}
            </div>
            <div className="mt-4 grid gap-4 sm:grid-cols-2">
              <Field label={t("topN")} hint={t("topNHint")}>
                <select value={topN} onChange={(e) => setTopN(Number(e.target.value))} className={inputClass} disabled={!sections.has("top")}>{TOP_SIZES.map((n) => <option key={n} value={n}>{n}</option>)}</select>
              </Field>
              <Field label={t("sort")}>
                <select value={sort} onChange={(e) => setSort(e.target.value as Sort)} className={inputClass} disabled={!sections.has("employees")}>
                  <option value="score">{t("sortScore")}</option>
                  <option value="department">{t("sortDepartment")}</option>
                  <option value="name">{t("sortName")}</option>
                </select>
              </Field>
            </div>
          </Step>

          <Step icon={IconPencil} title={t("cover")} hint={t("coverHint")}>
            <div className="grid gap-4">
              <Field label={t("title")}><input value={title} maxLength={200} onChange={(e) => setTitle(e.target.value)} placeholder={t("titlePlaceholder")} className={inputClass} /></Field>
              <Field label={t("note")} hint={`${note.length} / 1500`}><textarea value={note} maxLength={1500} rows={3} onChange={(e) => setNote(e.target.value)} placeholder={t("notePlaceholder")} className={`${inputClass} resize-y`} /></Field>
            </div>
          </Step>

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border/70 bg-surface-alt/50 px-5 py-4 sm:px-6">
            <p className="flex items-center gap-2 text-[13px] text-text-3"><IconShieldCheck size={16} className="shrink-0 text-success" />{t("qrNote")}</p>
            <div className="flex gap-2">
              <Button tone="ghost" onClick={reset}>{t("reset")}</Button>
              <Button icon={IconFileTypePdf} busy={busy} disabled={sections.size === 0 || datesBad} onClick={generate}>{t("generate")}</Button>
            </div>
          </div>
        </Card>

        <Card className="overflow-hidden xl:sticky xl:top-6">
          <div className="flex items-center justify-between px-5 py-4">
            <h2 className="text-[15px] font-bold text-text-1">{t("history")}</h2>
            {waiting && <span className="flex items-center gap-1.5 text-xs font-semibold text-warning"><IconLoader2 size={14} className="animate-spin" />{t("working")}</span>}
          </div>
          {reports.length === 0 ? (
            <EmptyState icon={IconFileTypePdf} title={t("empty")} hint={t("emptyHint")} />
          ) : (
            <ul className="max-h-[70vh] divide-y divide-border/70 overflow-y-auto">
              {reports.map((r) => (
                <li key={r.id} className="px-5 py-4">
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="text-xs font-bold tracking-wide text-accent">{r.number}</p>
                      <p className="mt-0.5 truncate text-sm font-semibold text-text-1" title={r.title}>{r.title}</p>
                      <p className="mt-0.5 text-xs text-text-3">{r.period} · {fmtDateTime(r.created_at)}{r.created_by ? ` · ${r.created_by}` : ""}</p>
                    </div>
                    <Pill tone={STATUS_TONE[r.status]} icon={r.status === "pending" ? IconLoader2 : undefined}>{t(`status.${r.status}`)}</Pill>
                  </div>
                  {r.status === "completed" && (
                    <>
                      <div className="mt-3 grid grid-cols-3 gap-2 text-center">
                        {([
                          [r.summary.teachers ?? 0, t("teachers")],
                          [fmtScore(r.summary.average_score ?? 0), t("average")],
                          [r.summary.documents ?? 0, t("documents")],
                        ] as const).map(([value, label]) => (
                          <div key={label} className="rounded-sm bg-surface-alt px-2 py-2">
                            <p className="text-[15px] font-extrabold tabular-nums text-text-1">{value}</p>
                            <p className="text-[11px] text-text-3">{label}</p>
                          </div>
                        ))}
                      </div>
                      <div className="mt-3 flex flex-wrap items-center gap-2">
                        <a href={`/api/v1/reports/council/${r.id}/download`} className="inline-flex h-9 items-center gap-1.5 rounded-sm bg-accent px-3.5 text-[13px] font-semibold text-white transition hover:brightness-110 active:scale-[0.97] dark:text-[#0e0c18]">
                          <IconDownload size={16} />PDF{r.pages ? ` · ${t("pages", { n: r.pages })}` : ""}{r.size_bytes ? ` · ${fmtSize(r.size_bytes)}` : ""}
                        </a>
                        <a href={r.verify_url} target="_blank" rel="noopener" className="inline-flex h-9 items-center gap-1.5 rounded-sm px-3 text-[13px] font-semibold text-text-2 transition hover:bg-surface-alt hover:text-text-1">
                          <IconExternalLink size={16} />{t("verify")}
                        </a>
                      </div>
                    </>
                  )}
                  {r.status === "failed" && <p className="mt-2 text-xs text-danger">{t("failed")}</p>}
                  {r.status !== "pending" && (isAdmin || r.created_by_id === meId) && (
                    <button type="button" onClick={() => setDeleting(r)} className="mt-2 inline-flex items-center gap-1 text-xs font-semibold text-text-3 transition hover:text-danger">
                      <IconTrash size={14} />{t("delete")}
                    </button>
                  )}
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
      {deleting && (
        <ConfirmDialog
          title={t("deleteTitle")}
          text={t("deleteText", { number: deleting.number ?? "" })}
          label={t("delete")}
          onClose={() => setDeleting(null)}
          onConfirm={async () => {
            try {
              await api(`/reports/council/${deleting.id}`, { method: "DELETE" });
              setReports((prev) => prev.filter((x) => x.id !== deleting.id));
              toast.ok(t("deleted"));
            } catch (error) {
              toast.fail(error);
            }
          }}
        />
      )}
    </div>
  );
}
