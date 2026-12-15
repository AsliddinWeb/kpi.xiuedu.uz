"use client";

import { IconAlertTriangle, IconBan, IconGauge, IconKey, IconLockOpen, IconPencil, IconRefresh, IconShieldOff, IconUserCheck, IconUserOff } from "@/components/icons";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import Button from "@/components/ui/Button";
import { Avatar, Card, Notice, Pill } from "@/components/ui/kit";
import Overlay from "@/components/ui/Overlay";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/client";
import type { Department } from "@/lib/departments";
import type { Employee } from "@/lib/employees";
import { roleKey } from "@/lib/roles";
import { fmtDateTime } from "@/lib/format";
import EmployeeForm from "./EmployeeForm";

type Confirm = { title: string; text: string; label: string; danger: boolean; run: () => Promise<unknown> };

export default function EmployeeView({ employee: e, employees, departments, viewer }: { employee: Employee; employees: Employee[]; departments: Department[]; viewer: { id: number; isAdmin: boolean; isSuper: boolean } }) {
  const t = useTranslations("employees");
  const tr = useTranslations("roles");
  const tt = useTranslations("track");
  const tu = useTranslations("ui");
  const toast = useToast();
  const router = useRouter();
  const [editing, setEditing] = useState(false);
  const [confirm, setConfirm] = useState<Confirm | null>(null);
  const [password, setPassword] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const department = departments.find((d) => d.id === e.department_id);
  const position = departments.flatMap((d) => d.positions).find((p) => p.id === e.position_id);
  const manager = employees.find((x) => x.id === e.manager_id);
  const manageable = viewer.isAdmin && e.id !== viewer.id && (viewer.isSuper || e.role === "employee" || e.role === "manager");

  async function run(action: () => Promise<unknown>, message?: string) {
    setBusy(true);
    try {
      await action();
      if (message) toast.ok(message);
      setConfirm(null);
    } catch (error) {
      toast.fail(error);
    }
    router.refresh();
    setBusy(false);
  }

  const facts: [string, string | null | undefined][] = [
    [t("email"), e.email],
    [t("phone"), e.hemis_phone],
    [t("department"), department?.name ?? e.hemis_department_name],
    [t("position"), e.hemis_staff_position_name ?? position?.title],
    [t("academicDegree"), [e.hemis_academic_degree_name, e.hemis_academic_rank_name].filter(Boolean).join(", ") || t(`academicDegreeValues.${e.academic_degree}`)],
    [t("employmentStatus"), e.hemis_employment_status_name],
    [t("manager"), manager?.full_name],
    [t("hemisNumber"), e.hemis_employee_id_number],
    [t("syncedAt"), e.hemis_rest_synced_at && fmtDateTime(e.hemis_rest_synced_at)],
    [t("lastLogin"), e.last_login_at ? fmtDateTime(e.last_login_at) : t("never")],
  ];

  return (
    <div className="space-y-5">
      <Card>
        <div className="flex flex-wrap items-center gap-4 p-5">
          <Avatar name={e.full_name} src={e.photo_url} size={64} />
          <div className="min-w-0 flex-1 basis-64">
            <h1 className="text-lg font-bold text-text-1 lg:text-xl">{e.full_name}</h1>
            <div className="mt-2 flex flex-wrap gap-1.5">
              <Pill>{tr(roleKey(e))}{e.role_locked && e.auth_provider === "hemis" ? ` (${t("manual")})` : ""}</Pill>
              {e.is_teacher && e.kpi_track && <Pill tone="accent">{tt(e.kpi_track)}{e.track_locked ? ` (${t("manual")})` : ""}</Pill>}
              {e.totp_enabled && <Pill tone="success">2FA</Pill>}
              {e.is_restricted && <Pill tone="danger">{t("restricted")}</Pill>}
              {!e.is_active && <Pill tone="danger">{t("inactive")}</Pill>}
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            {e.is_teacher && <Link href={`/dashboard/my-kpi?user=${e.id}`} className="flex h-10 items-center gap-1.5 rounded-sm border border-border px-4 text-sm font-semibold text-text-1 hover:bg-surface-alt"><IconGauge size={17} />{t("openKpi")}</Link>}
            {manageable && <Button icon={IconPencil} onClick={() => setEditing(true)}>{t("edit")}</Button>}
          </div>
        </div>
        {e.hemis_sync_error && <div className="border-t border-border p-4"><Notice tone="warning" icon={IconAlertTriangle}>{t("syncError", { error: e.hemis_sync_error })}</Notice></div>}
        <dl className="grid gap-x-8 gap-y-4 border-t border-border p-5 text-sm sm:grid-cols-2 xl:grid-cols-3">
          {facts.filter(([, value]) => value).map(([label, value]) => (
            <div key={label}><dt className="text-xs text-text-3">{label}</dt><dd className="mt-0.5 break-words text-text-1">{value}</dd></div>
          ))}
        </dl>
        {(e.hemis_positions?.length ?? 0) > 1 && (
          <div className="border-t border-border p-5">
            <h2 className="text-sm font-bold text-text-1">{t("hemisJobs")}</h2>
            <p className="mt-0.5 text-xs text-text-2">{t("hemisJobsHint")}</p>
            <ul className="mt-3 space-y-2">
              {e.hemis_positions!.map((job, i) => (
                <li key={i} className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-sm border border-border px-3.5 py-2.5 text-sm">
                  <Pill tone={job.kind === "teacher" ? "accent" : "neutral"}>{t(job.kind === "teacher" ? "jobTeacher" : "jobStaff")}</Pill>
                  <span className="font-semibold text-text-1">{job.position}</span>
                  <span className="min-w-0 text-text-2">{[job.department, job.form, job.rate].filter(Boolean).join(" · ")}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </Card>

      {viewer.isAdmin && (
        <Card className="p-5">
          <h2 className="text-base font-bold tracking-tight text-text-1">{t("accountActions")}</h2>
          <div className="mt-3 flex flex-wrap gap-2">
            {e.hemis_employee_id_number && <Button tone="outline" icon={IconRefresh} busy={busy && !confirm} onClick={() => run(() => api(`/users/${e.id}/hemis-sync`, { method: "POST" }), t("synced"))}>{t("syncNow")}</Button>}
            {manageable && (
              <>
                {e.auth_provider === "local" && (
                  <Button tone="outline" icon={IconKey} onClick={() => setConfirm({ title: t("resetPassword"), text: t("resetPasswordHint"), label: t("resetPassword"), danger: false, run: async () => setPassword((await api<{ temporary_password: string }>(`/users/${e.id}/reset-password`, { method: "POST" })).temporary_password) })}>{t("resetPassword")}</Button>
                )}
                {viewer.isSuper && e.totp_enabled && (
                  <Button tone="outline" icon={IconShieldOff} onClick={() => setConfirm({ title: t("resetTotp"), text: t("resetTotpHint"), label: t("resetTotp"), danger: true, run: () => api(`/users/${e.id}/reset-totp`, { method: "POST" }) })}>{t("resetTotp")}</Button>
                )}
                {e.is_teacher && (
                  <Button tone="outline" icon={e.is_restricted ? IconLockOpen : IconBan} onClick={() => setConfirm({ title: t(e.is_restricted ? "unrestrict" : "restrict"), text: t(e.is_restricted ? "unrestrictHint" : "restrictHint"), label: t(e.is_restricted ? "unrestrict" : "restrict"), danger: !e.is_restricted, run: () => api(`/users/${e.id}/restrict`, { method: "PATCH", json: { is_restricted: !e.is_restricted } }) })}>{t(e.is_restricted ? "unrestrict" : "restrict")}</Button>
                )}
                {e.is_active ? (
                  <Button tone="danger-ghost" icon={IconUserOff} onClick={() => setConfirm({ title: t("deactivate"), text: t("deactivateHint"), label: t("deactivate"), danger: true, run: () => api(`/users/${e.id}`, { method: "PATCH", json: { is_active: false } }) })}>{t("deactivate")}</Button>
                ) : (
                  <Button tone="outline" icon={IconUserCheck} onClick={() => run(() => api(`/users/${e.id}/restore`, { method: "PATCH" }), t("saved"))}>{t("restoreEmployee")}</Button>
                )}
              </>
            )}
          </div>
        </Card>
      )}

      {editing && (
        <Overlay title={t("editEmployee")} wide onClose={() => setEditing(false)}>
          <EmployeeForm
            employee={e}
            employees={employees}
            departments={departments}
            isSuper={viewer.isSuper}
            onCancel={() => setEditing(false)}
            onDone={() => {
              setEditing(false);
              router.refresh();
            }}
          />
        </Overlay>
      )}
      {confirm && (
        <Overlay title={confirm.title} variant="dialog" onClose={() => setConfirm(null)}>
          <p className="text-sm text-text-2">{confirm.text}</p>
          <div className="mt-5 flex justify-end gap-2">
            <Button tone="ghost" onClick={() => setConfirm(null)}>{tu("cancel")}</Button>
            <Button tone={confirm.danger ? "danger" : "primary"} busy={busy} onClick={() => run(confirm.run, t("saved"))}>{confirm.label}</Button>
          </div>
        </Overlay>
      )}
      {password && (
        <Overlay title={t("tempPassword")} variant="dialog" onClose={() => setPassword(null)}>
          <p className="text-sm text-text-2">{t("tempPasswordHint")}</p>
          <code className="mt-4 block select-all break-all rounded-sm bg-surface-alt px-4 py-3 text-center text-base font-semibold text-text-1">{password}</code>
        </Overlay>
      )}
    </div>
  );
}
