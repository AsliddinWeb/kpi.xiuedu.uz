"use client";

import { IconAlertTriangle, IconDownload, IconFileSpreadsheet, IconPlus, IconSearch, IconUsers, IconX } from "@/components/icons";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import Button from "@/components/ui/Button";
import { Avatar, Card, EmptyState, inputClass, PageHeader, Pill } from "@/components/ui/kit";
import FilePicker from "@/components/ui/FilePicker";
import Overlay from "@/components/ui/Overlay";
import Pager from "@/components/ui/Pager";
import Segmented from "@/components/ui/Segmented";
import TimeAgo from "@/components/ui/TimeAgo";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/client";
import type { Department } from "@/lib/departments";
import { fmtDate } from "@/lib/format";
import { roleKey } from "@/lib/roles";
import { plain } from "@/lib/search";
import type { Employee } from "@/lib/employees";
import EmployeeForm from "./EmployeeForm";

type ImportSummary = { total: number; created: number; failed: number; results: { row: number; email: string; status: "created" | "error"; error: string | null; temporary_password: string | null }[] };
type Filter = "all" | "titled" | "untitled" | "staff" | "attention" | "inactive";
type Sort = "newest" | "name" | "login" | "department";

const FILTERS: Filter[] = ["all", "titled", "untitled", "staff", "attention", "inactive"];
const SORTS: Sort[] = ["newest", "name", "login", "department"];
const SIZES = [25, 50, 100];
const DEGREES = ["none", "phd", "dsc", "dotsent", "professor"] as const;
const NEW_DAYS = 7;

const needsAttention = (e: Employee) => e.is_active && (!!e.hemis_sync_error || (e.auth_provider === "hemis" && (!e.department_id || !e.position_id || (e.role === "employee" && !e.role_locked && /^prorektor$/i.test(e.hemis_staff_position_name ?? "")))));
const MATCH: Record<Filter, (e: Employee) => boolean> = {
  all: (e) => e.is_active,
  titled: (e) => e.is_active && e.is_teacher && e.kpi_track === "titled",
  untitled: (e) => e.is_active && e.is_teacher && e.kpi_track === "untitled",
  staff: (e) => e.is_active && !e.is_teacher,
  attention: needsAttention,
  inactive: (e) => !e.is_active,
};
const time = (iso: string | null) => (iso ? new Date(iso).getTime() : 0);
const isNew = (e: Employee, now: number) => !!e.created_at && now - time(e.created_at) < NEW_DAYS * 86_400_000;
const pick = <T extends string | number>(value: string | null, allowed: readonly T[], fallback: T): T => allowed.find((a) => String(a) === value) ?? fallback;

export default function EmployeesView({ employees, departments, viewer }: { employees: Employee[]; departments: Department[]; viewer: { isAdmin: boolean; isSuper: boolean } }) {
  const t = useTranslations("employees");
  const tr = useTranslations("roles");
  const tt = useTranslations("track");
  const router = useRouter();
  const params = useSearchParams();
  // Holat manzilda saqlanadi: xodim kartasidan "orqaga" bosilganda filtr, tartib va sahifa joyida qoladi.
  const [filter, setFilter] = useState<Filter>(() => pick(params.get("tab"), FILTERS, "all"));
  const [department, setDepartment] = useState(() => params.get("dept") ?? "");
  const [role, setRole] = useState(() => params.get("role") ?? "");
  const [degree, setDegree] = useState(() => params.get("degree") ?? "");
  const [sort, setSort] = useState<Sort>(() => pick(params.get("sort"), SORTS, "newest"));
  const [query, setQuery] = useState(() => params.get("q") ?? "");
  const [size, setSize] = useState(() => pick(params.get("size"), SIZES, 25));
  const [page, setPage] = useState(() => Math.max(1, Number(params.get("page")) || 1));
  const [dialog, setDialog] = useState<"new" | "import" | null>(null);
  const [now] = useState(() => Date.now());
  const top = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const next = new URLSearchParams();
    const put = (key: string, value: string | number, fallback: string | number) => value !== fallback && next.set(key, String(value));
    put("tab", filter, "all");
    put("dept", department, "");
    put("role", role, "");
    put("degree", degree, "");
    put("sort", sort, "newest");
    put("q", query.trim(), "");
    put("size", size, 25);
    put("page", page, 1);
    const search = next.toString() ? `?${next}` : "";
    if (search !== window.location.search) window.history.replaceState(null, "", `${window.location.pathname}${search}`);
  }, [filter, department, role, degree, sort, query, size, page]);

  const names = useMemo(() => new Map(departments.map((d) => [d.id, d.name])), [departments]);
  const positions = useMemo(() => new Map(departments.flatMap((d) => d.positions.map((p) => [p.id, p.title]))), [departments]);
  // Fakultet tanlansa, unga qarashli kafedralar ham kiradi.
  const scope = useMemo(() => {
    if (!department) return null;
    const ids = new Set([Number(department)]);
    for (let size = 0; size !== ids.size; ) {
      size = ids.size;
      for (const d of departments) if (d.parent_department_id && ids.has(d.parent_department_id)) ids.add(d.id);
    }
    return ids;
  }, [department, departments]);

  const departmentOf = (e: Employee) => (e.department_id && names.get(e.department_id)) || e.hemis_department_name || "";
  const positionOf = (e: Employee) => e.hemis_staff_position_name ?? (e.position_id ? positions.get(e.position_id) : undefined) ?? "";
  const roles = useMemo(() => [...new Set(employees.map(roleKey))].sort((a, b) => tr(a).localeCompare(tr(b))), [employees, tr]);
  const needle = plain(query);

  // Holat bo'limidan tashqari filtrlar: bo'limlar soni shu bo'yicha hisoblanadi, shunda raqamlar ko'rinayotgan ro'yxatga mos keladi.
  const narrowed = employees.filter(
    (e) =>
      (!scope || (e.department_id !== null && scope.has(e.department_id))) &&
      (!role || roleKey(e) === role) &&
      (!degree || e.academic_degree === degree) &&
      (!needle || plain(`${e.full_name} ${e.email} ${e.hemis_employee_id_number ?? ""} ${positionOf(e)} ${departmentOf(e)}`).includes(needle)),
  );
  const byName = (a: Employee, b: Employee) => a.full_name.localeCompare(b.full_name);
  const ORDER: Record<Sort, (a: Employee, b: Employee) => number> = {
    newest: (a, b) => time(b.created_at) - time(a.created_at) || b.id - a.id,
    name: byName,
    login: (a, b) => time(b.last_login_at) - time(a.last_login_at) || byName(a, b),
    department: (a, b) => (departmentOf(a) || "\uffff").localeCompare(departmentOf(b) || "\uffff") || byName(a, b),
  };
  const shown = narrowed.filter(MATCH[filter]).sort(ORDER[sort]);
  const pageCount = Math.max(1, Math.ceil(shown.length / size));
  const current = Math.min(page, pageCount);
  const visible = shown.slice((current - 1) * size, current * size);
  const active = !!(department || role || degree || query.trim());

  // Har qanday filtr o'zgarsa birinchi sahifaga qaytiladi.
  function change<T>(set: (value: T) => void) {
    return (value: T) => {
      set(value);
      setPage(1);
    };
  }
  function reset() {
    setDepartment("");
    setRole("");
    setDegree("");
    setQuery("");
    setPage(1);
  }
  function goTo(next: number) {
    setPage(next);
    top.current?.scrollIntoView({ block: "start", behavior: "smooth" });
  }

  const select = `${inputClass} sm:!w-auto sm:max-w-52`;
  return (
    <div>
      <PageHeader title={t("heading")} hint={t("hint")}>
        {viewer.isAdmin && (
          <>
            <Button tone="outline" icon={IconFileSpreadsheet} onClick={() => setDialog("import")}>{t("excelImport")}</Button>
            <Button icon={IconPlus} onClick={() => setDialog("new")}>{t("addEmployee")}</Button>
          </>
        )}
      </PageHeader>

      <div ref={top} className="mb-3 flex scroll-mt-24 flex-wrap items-center justify-between gap-3">
        <Segmented
          label={t("status")}
          value={filter}
          onChange={change(setFilter)}
          items={FILTERS.filter((value) => value === "all" || value === filter || employees.some(MATCH[value])).map((value) => ({
            value,
            label: t(`filter.${value}`),
            count: narrowed.filter(MATCH[value]).length,
          }))}
        />
        <label className="flex w-full items-center gap-2 text-xs font-medium text-text-2 sm:w-auto">
          {t("sortBy")}
          <select value={sort} onChange={(e) => change(setSort)(e.target.value as Sort)} className={select}>
            {SORTS.map((s) => <option key={s} value={s}>{t(`sort.${s}`)}</option>)}
          </select>
        </label>
      </div>

      <div className="mb-4 flex flex-wrap items-center gap-2.5">
        <label className="relative min-w-60 flex-1 sm:max-w-xs">
          <span className="sr-only">{t("search")}</span>
          <IconSearch size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-text-3" />
          <input type="search" value={query} onChange={(e) => change(setQuery)(e.target.value)} placeholder={t("searchPlaceholder")} className={`${inputClass} pl-9`} />
        </label>
        <select aria-label={t("department")} value={department} onChange={(e) => change(setDepartment)(e.target.value)} className={select}>
          <option value="">{t("allDepartments")}</option>
          {departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
        </select>
        <select aria-label={t("role")} value={role} onChange={(e) => change(setRole)(e.target.value)} className={select}>
          <option value="">{t("allRoles")}</option>
          {roles.map((r) => <option key={r} value={r}>{tr(r)}</option>)}
        </select>
        <select aria-label={t("academicDegree")} value={degree} onChange={(e) => change(setDegree)(e.target.value)} className={select}>
          <option value="">{t("allDegrees")}</option>
          {DEGREES.map((d) => <option key={d} value={d}>{t(`academicDegreeValues.${d}`)}</option>)}
        </select>
        {active && <Button tone="ghost" size="sm" icon={IconX} onClick={reset}>{t("clearFilters")}</Button>}
      </div>

      <Card className="overflow-hidden">
        {visible.length === 0 ? (
          <EmptyState icon={IconUsers} title={t("noResults")}>
            {active && <Button tone="outline" size="sm" onClick={reset}>{t("clearFilters")}</Button>}
          </EmptyState>
        ) : (
          <ul className="divide-y divide-border">
            {visible.map((e) => (
              <li key={e.id}>
                <Link href={`/dashboard/employees/${e.id}`} className="flex flex-wrap items-center gap-x-4 gap-y-2 px-5 py-3 transition-colors hover:bg-surface-alt">
                  <Avatar name={e.full_name} src={e.photo_url} size={38} />
                  <span className="min-w-0 flex-1 basis-60">
                    <span className="flex items-center gap-2">
                      <span className="truncate text-sm font-semibold text-text-1">{e.full_name}</span>
                      {isNew(e, now) && <Pill tone="success">{t("isNew")}</Pill>}
                    </span>
                    <span className="block text-xs text-text-2">{[positionOf(e), departmentOf(e)].filter(Boolean).join(", ") || e.email}</span>
                  </span>
                  <span className="flex flex-wrap items-center gap-1.5">
                    {roleKey(e) !== "employee" && roleKey(e) !== "teacher" && <Pill>{tr(e.role)}</Pill>}
                    {e.is_teacher && e.kpi_track && <Pill tone="accent">{tt(e.kpi_track)}</Pill>}
                    {needsAttention(e) && <Pill tone="warning" icon={IconAlertTriangle}>{t("filter.attention")}</Pill>}
                    {e.is_restricted && <Pill tone="danger">{t("restricted")}</Pill>}
                    {!e.is_active && <Pill tone="danger">{t("inactive")}</Pill>}
                  </span>
                  <span className="hidden w-36 shrink-0 text-right text-xs text-text-3 md:block">
                    {sort === "login" ? (
                      e.last_login_at ? <TimeAgo iso={e.last_login_at} /> : t("never")
                    ) : sort === "newest" && e.created_at ? (
                      t("addedOn", { date: fmtDate(e.created_at) })
                    ) : null}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        )}
        {shown.length > 0 && (
          <div className="flex flex-wrap items-center gap-3 border-t border-border px-5 py-3">
            <div className="flex-1"><Pager page={current} size={size} total={shown.length} onPage={goTo} /></div>
            <label className="flex items-center gap-2 text-xs text-text-2">
              {t("perPage")}
              <select value={size} onChange={(e) => change(setSize)(Number(e.target.value))} className={`${inputClass} !h-9 !w-auto !py-1`}>
                {SIZES.map((n) => <option key={n} value={n}>{n}</option>)}
              </select>
            </label>
          </div>
        )}
      </Card>

      {dialog === "new" && (
        <Overlay title={t("newEmployee")} wide onClose={() => setDialog(null)}>
          <EmployeeForm employee={null} employees={employees} departments={departments} isSuper={viewer.isSuper} onCancel={() => setDialog(null)} onDone={(saved) => router.push(`/dashboard/employees/${saved.id}`)} />
        </Overlay>
      )}
      {dialog === "import" && <ImportDialog onClose={() => setDialog(null)} />}
    </div>
  );
}

function ImportDialog({ onClose }: { onClose: () => void }) {
  const t = useTranslations("employees");
  const toast = useToast();
  const router = useRouter();
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [summary, setSummary] = useState<ImportSummary | null>(null);

  async function submit() {
    if (!file) return;
    setBusy(true);
    const form = new FormData();
    form.set("file", file);
    try {
      setSummary(await api<ImportSummary>("/users/import", { method: "POST", form }));
      router.refresh();
    } catch (error) {
      toast.fail(error);
    }
    setBusy(false);
  }

  return (
    <Overlay title={t("excelImport")} variant="dialog" wide onClose={onClose}>
      {summary ? (
        <div className="space-y-3">
          <p className="text-sm font-semibold text-text-1">{t("importSummary", { total: summary.total, created: summary.created, failed: summary.failed })}</p>
          <p className="text-xs text-text-2">{t("tempPasswordHint")}</p>
          <ul className="divide-y divide-border rounded-sm border border-border text-sm">
            {summary.results.map((r) => (
              <li key={r.row} className="flex flex-wrap justify-between gap-2 px-3 py-2">
                <span className="text-text-1">{r.row}. {r.email}</span>
                {r.status === "created" ? <code className="select-all text-text-2">{r.temporary_password}</code> : <span className="text-danger">{r.error}</span>}
              </li>
            ))}
          </ul>
        </div>
      ) : (
        <div className="space-y-4">
          <p className="text-sm text-text-2">{t("excelColumns")}</p>
          <FilePicker label={t("pickFile")} accept=".xlsx" file={file} onPick={setFile} />
          <div className="flex flex-wrap items-center justify-between gap-2">
            <a href="/api/v1/users/import-template" className="flex items-center gap-1.5 text-sm font-medium text-accent hover:underline"><IconDownload size={16} />{t("downloadTemplate")}</a>
            <Button busy={busy} disabled={!file} onClick={submit}>{t("import")}</Button>
          </div>
        </div>
      )}
    </Overlay>
  );
}
