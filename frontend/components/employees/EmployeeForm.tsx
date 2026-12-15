"use client";

import { IconInfoCircle } from "@/components/icons";
import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import Button from "@/components/ui/Button";
import { Field, inputClass, Notice } from "@/components/ui/kit";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/client";
import type { Department } from "@/lib/departments";
import type { AcademicDegree, Employee } from "@/lib/employees";

const BASIC = ["employee", "manager"];
const PRIVILEGED = ["quality_control", "admin", "rector", "prorektor_birinchi", "prorektor_oquv", "prorektor_xalqaro"];
const DEGREES: AcademicDegree[] = ["none", "phd", "dsc", "dotsent", "professor"];

export default function EmployeeForm({
  employee,
  employees,
  departments,
  isSuper,
  onDone,
  onCancel,
}: {
  employee: Employee | null;
  employees: Employee[];
  departments: Department[];
  isSuper: boolean;
  onDone: (saved: Employee) => void;
  onCancel: () => void;
}) {
  const t = useTranslations("employees");
  const tr = useTranslations("roles");
  const tt = useTranslations("track");
  const tu = useTranslations("ui");
  const toast = useToast();
  const id = (value: number | null | undefined) => (value == null ? "" : String(value));
  const [initial] = useState({
    email: employee?.email ?? "",
    password: "",
    full_name: employee?.full_name ?? "",
    role: !employee ? "employee" : employee.role_locked || employee.auth_provider !== "hemis" ? employee.role : "auto",
    department_id: id(employee?.department_id),
    position_id: id(employee?.position_id),
    manager_id: id(employee?.manager_id),
    academic_degree: employee?.academic_degree ?? "none",
    is_teacher: employee?.is_teacher ?? false,
    kpi_track: employee?.track_locked ? (employee.kpi_track ?? "auto") : "auto",
    hemis_employee_id_number: employee?.hemis_employee_id_number ?? "",
    bonus_fund_override: id(employee?.bonus_fund_override),
  });
  const [form, setForm] = useState(initial);
  const [busy, setBusy] = useState(false);
  const set = (patch: Partial<typeof form>) => setForm({ ...form, ...patch });

  // HEMIS'dan to'ldiriladigan odamda ism va lavozimni shu yerda o'zgartirish foydasiz: keyingi kirishda HEMIS'niki qaytadi.
  const fromHemis = !!employee?.hemis_rest_synced_at;
  const roles = [...(employee?.auth_provider === "hemis" ? ["auto"] : []), ...BASIC, ...(isSuper ? PRIVILEGED : [])];
  const department = departments.find((d) => String(d.id) === form.department_id);
  const managers = employees.filter((e) => e.is_active && e.id !== employee?.id && e.role !== "employee");

  async function submit(event: FormEvent) {
    event.preventDefault();
    const number = (value: string) => (value ? Number(value) : null);
    const body = (f: typeof form) => ({
      full_name: f.full_name.trim(),
      role: f.role,
      department_id: number(f.department_id),
      position_id: number(f.position_id),
      manager_id: number(f.manager_id),
      academic_degree: f.academic_degree,
      is_teacher: f.is_teacher,
      hemis_employee_id_number: f.hemis_employee_id_number.trim() || null,
      bonus_fund_override: number(f.bonus_fund_override),
      kpi_track: f.kpi_track,
    });
    const { kpi_track: track, ...shared } = body(form);
    // Faqat o'zgargan maydonlar yuboriladi: oyna ochiq turganda HEMIS yangilagan ma'lumot eskisi bilan bosilmaydi.
    const was = body(initial) as Record<string, unknown>;
    const changed = Object.fromEntries(Object.entries({ ...shared, kpi_track: track }).filter(([key, value]) => value !== was[key]));
    // Bo'linma va lavozim birga tekshiriladi.
    if ("position_id" in changed) changed.department_id = shared.department_id;
    if (employee && Object.keys(changed).length === 0) return onCancel();
    setBusy(true);
    try {
      const saved = employee
        ? await api<Employee>(`/users/${employee.id}`, { method: "PATCH", json: changed })
        : await api<Employee>("/users", { method: "POST", json: { ...shared, email: form.email.trim(), password: form.password } });
      toast.ok(t("saved"));
      onDone(saved);
    } catch (error) {
      toast.fail(error);
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-5">
      {fromHemis && <Notice tone="accent" icon={IconInfoCircle}>{t("hemisManaged")}</Notice>}
      {!employee && <Notice icon={IconInfoCircle}>{t("newEmployeeHint")}</Notice>}
      {!employee && (
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t("email")}><input data-autofocus type="email" required value={form.email} onChange={(e) => set({ email: e.target.value })} className={inputClass} /></Field>
          <Field label={t("password")} hint={t("passwordHint")}><input type="password" required minLength={12} autoComplete="new-password" value={form.password} onChange={(e) => set({ password: e.target.value })} className={inputClass} /></Field>
        </div>
      )}
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t("fullName")}><input required maxLength={255} disabled={fromHemis} value={form.full_name} onChange={(e) => set({ full_name: e.target.value })} className={inputClass} /></Field>
        <Field label={t("role")} hint={t("roleHint")}>
          <select value={form.role} disabled={!roles.includes(form.role)} onChange={(e) => set({ role: e.target.value })} className={inputClass}>
            {(roles.includes(form.role) ? roles : [form.role]).map((r) => <option key={r} value={r}>{r === "auto" ? employee!.role_locked ? t("roleAutoPlain") : t("roleAuto", { role: tr(employee!.role) }) : tr(r)}</option>)}
          </select>
        </Field>
        <Field label={t("hemisNumber")} hint={t("hemisNumberHint")}><input inputMode="numeric" pattern="[0-9]{3,20}" value={form.hemis_employee_id_number} onChange={(e) => set({ hemis_employee_id_number: e.target.value })} className={inputClass} /></Field>
        <Field label={t("manager")}>
          <select value={form.manager_id} onChange={(e) => set({ manager_id: e.target.value })} className={inputClass}><option value="">{t("noManager")}</option>{managers.map((m) => <option key={m.id} value={m.id}>{m.full_name}</option>)}</select>
        </Field>
        <Field label={t("department")}>
          <select disabled={fromHemis} value={form.department_id} onChange={(e) => set({ department_id: e.target.value, position_id: "" })} className={inputClass}><option value="">{t("noDepartment")}</option>{departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</select>
        </Field>
        <Field label={t("position")}>
          <select disabled={fromHemis || !department} value={form.position_id} onChange={(e) => set({ position_id: e.target.value })} className={inputClass}><option value="">{t("noPosition")}</option>{department?.positions.filter((p) => p.department_id === department.id).map((p) => <option key={p.id} value={p.id}>{p.title}</option>)}</select>
        </Field>
        <Field label={t("academicDegree")}>
          <select disabled={fromHemis} value={form.academic_degree} onChange={(e) => set({ academic_degree: e.target.value as AcademicDegree })} className={inputClass}>{DEGREES.map((d) => <option key={d} value={d}>{t(`academicDegreeValues.${d}`)}</option>)}</select>
        </Field>
        <Field label={t("bonusFundOverride")}><input type="number" min={0} value={form.bonus_fund_override} onChange={(e) => set({ bonus_fund_override: e.target.value })} className={inputClass} /></Field>
      </div>
      <div className="space-y-4 rounded-sm bg-surface-alt px-4 py-4">
        <label className="flex items-start gap-2.5 text-sm text-text-1">
          <input type="checkbox" disabled={fromHemis} checked={form.is_teacher} onChange={(e) => set({ is_teacher: e.target.checked })} className="mt-0.5 accent-[var(--accent)]" />
          <span>{t("isTeacher")}<span className="block text-xs text-text-2">{t("isTeacherHint")}</span></span>
        </label>
        {employee && (
          <Field label={t("track")} hint={t("trackHint")}>
            <select value={form.kpi_track} onChange={(e) => set({ kpi_track: e.target.value })} className={inputClass}>
              <option value="auto">{t("trackAuto")}</option>
              <option value="titled">{tt("titled")}</option>
              <option value="untitled">{tt("untitled")}</option>
            </select>
          </Field>
        )}
      </div>
      <div className="flex justify-end gap-2">
        <Button tone="ghost" onClick={onCancel}>{tu("cancel")}</Button>
        <Button type="submit" busy={busy}>{tu("save")}</Button>
      </div>
    </form>
  );
}
