"use client";

import { IconAlertTriangle, IconDownload, IconFileSpreadsheet, IconPlus, IconSearch, IconUsers } from "@/components/icons";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import Button from "@/components/ui/Button";
import { Avatar, Card, EmptyState, inputClass, PageHeader, Pill } from "@/components/ui/kit";
import FilePicker from "@/components/ui/FilePicker";
import Overlay from "@/components/ui/Overlay";
import Segmented from "@/components/ui/Segmented";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/client";
import type { Department } from "@/lib/departments";
import { plain } from "@/lib/search";
import type { Employee } from "@/lib/employees";
import EmployeeForm from "./EmployeeForm";

type ImportSummary = { total: number; created: number; failed: number; results: { row: number; email: string; status: "created" | "error"; error: string | null; temporary_password: string | null }[] };
type Filter = "all" | "titled" | "untitled" | "staff" | "attention" | "inactive";

const PAGE = 50;
const needsAttention = (e: Employee) => e.is_active && (!!e.hemis_sync_error || (e.auth_provider === "hemis" && (!e.department_id || !e.position_id || (e.role === "employee" && !e.role_locked && /^prorektor$/i.test(e.hemis_staff_position_name ?? "")))));
const MATCH: Record<Filter, (e: Employee) => boolean> = {
  all: (e) => e.is_active,
  titled: (e) => e.is_active && e.is_teacher && e.kpi_track === "titled",
  untitled: (e) => e.is_active && e.is_teacher && e.kpi_track === "untitled",
  staff: (e) => e.is_active && !e.is_teacher,
  attention: needsAttention,
  inactive: (e) => !e.is_active,
};

export default function EmployeesView({ employees, departments, viewer }: { employees: Employee[]; departments: Department[]; viewer: { isAdmin: boolean; isSuper: boolean } }) {
  const t = useTranslations("employees");
  const tr = useTranslations("roles");
  const tt = useTranslations("track");
  const router = useRouter();
  const [filter, setFilter] = useState<Filter>("all");
  const [department, setDepartment] = useState("");
  const [query, setQuery] = useState("");
  const [limit, setLimit] = useState(PAGE);
  const [dialog, setDialog] = useState<"new" | "import" | null>(null);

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

  const needle = plain(query);
  const shown = employees
    .filter((e) => MATCH[filter](e) && (!scope || (e.department_id !== null && scope.has(e.department_id))) && (!needle || plain(`${e.full_name} ${e.email} ${e.hemis_employee_id_number ?? ""}`).includes(needle)))
    .sort((a, b) => a.full_name.localeCompare(b.full_name));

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

      <div className="mb-4 flex flex-wrap items-center gap-3">
        <Segmented
          label={t("status")}
          value={filter}
          onChange={(value) => {
            setFilter(value);
            setLimit(PAGE);
          }}
          items={(["all", "titled", "untitled", "staff", "attention", "inactive"] as const)
            .filter((value) => value === "all" || employees.some(MATCH[value]))
            .map((value) => ({ value, label: t(`filter.${value}`), count: employees.filter(MATCH[value]).length }))}
        />
        <select aria-label={t("department")} value={department} onChange={(e) => setDepartment(e.target.value)} className={`${inputClass} !w-auto max-w-full sm:max-w-64`}>
          <option value="">{t("allDepartments")}</option>
          {departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
        </select>
        <label className="relative min-w-64 flex-1 sm:max-w-sm">
          <span className="sr-only">{t("search")}</span>
          <IconSearch size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-text-3" />
          <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder={t("searchPlaceholder")} className={`${inputClass} pl-9`} />
        </label>
      </div>

      <Card className="overflow-hidden">
        {shown.length === 0 ? (
          <EmptyState icon={IconUsers} title={t("noResults")} />
        ) : (
          <ul className="divide-y divide-border">
            {shown.slice(0, limit).map((e) => (
              <li key={e.id}>
                <Link href={`/dashboard/employees/${e.id}`} className="flex flex-wrap items-center gap-x-4 gap-y-2 px-5 py-3 transition-colors hover:bg-surface-alt">
                  <Avatar name={e.full_name} src={e.hemis_image_url ?? e.hemis_picture_url} size={38} />
                  <span className="min-w-0 flex-1 basis-60">
                    <span className="block text-sm font-semibold text-text-1">{e.full_name}</span>
                    <span className="block text-xs text-text-2">
                      {[e.hemis_staff_position_name ?? (e.position_id && positions.get(e.position_id)), (e.department_id && names.get(e.department_id)) || e.hemis_department_name].filter(Boolean).join(", ") || e.email}
                    </span>
                  </span>
                  <span className="flex flex-wrap items-center gap-1.5">
                    {e.role !== "employee" && <Pill>{tr(e.role)}</Pill>}
                    {e.is_teacher && e.kpi_track && <Pill tone="accent">{tt(e.kpi_track)}</Pill>}
                    {needsAttention(e) && <Pill tone="warning" icon={IconAlertTriangle}>{t("filter.attention")}</Pill>}
                    {e.is_restricted && <Pill tone="danger">{t("restricted")}</Pill>}
                    {!e.is_active && <Pill tone="danger">{t("inactive")}</Pill>}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        )}
        {shown.length > limit && (
          <div className="border-t border-border p-3 text-center"><Button tone="ghost" size="sm" onClick={() => setLimit(limit + PAGE)}>{t("more", { n: shown.length - limit })}</Button></div>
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
