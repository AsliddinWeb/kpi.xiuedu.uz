import { IconChevronLeft, IconChevronRight, IconHistory } from "@/components/icons";
import { getTranslations } from "next-intl/server";
import Link from "next/link";
import { redirect } from "next/navigation";
import { isOversight } from "@/components/dashboard/nav-items";
import Button from "@/components/ui/Button";
import { Card, EmptyState, inputClass, PageHeader, Pill, type Tone } from "@/components/ui/kit";
import { getAuditLog, type AuditLogEntry } from "@/lib/audit";
import { describeDetails } from "@/lib/auditDetails";
import { getMe } from "@/lib/auth";
import { getEmployees } from "@/lib/employees";
import { fmtDateTime } from "@/lib/format";

const PAGE = 30;
const ACTIONS = [
  "login", "login_failed", "account_locked", "logout", "session_token_reuse", "revoke_sessions", "change_password", "reset_password", "reset_totp",
  "totp_enabled", "totp_disabled", "hemis_sync", "assign_template", "create", "update", "delete", "restore", "restrict", "unrestrict", "submit", "resubmit",
  "withdraw", "verify", "return", "score", "view_file", "recommend", "approve", "reject", "approve_bonus", "create_export", "declare", "acknowledge",
  "upload_document", "resolve", "set_deadline", "set_responsibles", "refresh_assignments", "revoke", "generate", "close", "complete_setup",
  "created", "submitted", "agreed", "approved", "returned", "reviewed", "reported", "report_accepted", "report_returned", "item_proposed", "item_accepted", "item_rejected",
  "item_changed", "item_removed", "item_done", "hours_refreshed", "auto_role", "auto_responsible", "set_norm",
];
const ENTITIES = [
  "user", "ariza", "correction_act", "kpi_template", "kpi_category", "kpi_result", "department", "position", "correction_plan", "force_majeure",
  "period_deadline", "incentive", "work_plan", "summary", "bonus_approval", "payroll_export", "company_settings",
];
const DANGER = new Set(["login_failed", "account_locked", "session_token_reuse", "delete", "reject", "return", "restrict", "revoke", "reset_totp", "totp_disabled", "returned", "report_returned", "item_rejected"]);
const SUCCESS = new Set(["approve", "verify", "score", "restore", "unrestrict", "resolve", "totp_enabled", "approve_bonus", "recommend", "agreed", "approved", "report_accepted", "item_accepted"]);
const toneOf = (action: string): Tone => (DANGER.has(action) ? "danger" : SUCCESS.has(action) ? "success" : "neutral");

export default async function AuditLogPage({ searchParams }: { searchParams: Promise<{ page?: string; action?: string; entity?: string; user?: string }> }) {
  const [me, params, t, all] = await Promise.all([getMe(), searchParams, getTranslations("auditLog"), getTranslations()]);
  if (!me || !isOversight({ role: me.role, caps: me.capabilities })) redirect("/dashboard");
  const page = Math.max(1, Number(params.page) || 1);
  const filters = { action: params.action, entity: params.entity, userId: params.user };
  const [{ total, items }, people] = await Promise.all([getAuditLog(PAGE, (page - 1) * PAGE, filters), getEmployees()]);
  const pages = Math.max(1, Math.ceil(total / PAGE));
  const href = (target: number) => `/dashboard/audit-log?${new URLSearchParams({ ...(params.action && { action: params.action }), ...(params.entity && { entity: params.entity }), ...(params.user && { user: params.user }), page: String(target) })}`;
  if (page > pages) redirect(href(pages)); // eski havola: jurnal filtrdan keyin qisqargan
  const names = new Map(people.map((p) => [p.id, p.full_name]));
  // O'z hisobi ustidagi amalda (kirish, parol) ism ikki marta yozilmaydi.
  const subject = (e: AuditLogEntry) => (e.entity === "user" && e.entity_id === e.user_id ? "" : e.entity === "user" && e.entity_id ? (names.get(e.entity_id) ?? `${label("entities", e.entity)} №${e.entity_id}`) : `${label("entities", e.entity)}${e.entity_id ? ` №${e.entity_id}` : ""}`);
  const details = (e: AuditLogEntry) => describeDetails(e.details, all as never, names);
  const label = (group: "actions" | "entities", key: string) => (t.has(`${group}.${key}`) ? t(`${group}.${key}`) : key);

  return (
    <div>
      <PageHeader title={t("heading")} hint={t("hint")} />
      <form method="get" className="mb-4 flex flex-wrap gap-3">
        <select name="user" aria-label={t("columnUser")} defaultValue={params.user ?? ""} className={`${inputClass} !w-auto max-w-60`}><option value="">{t("allUsers")}</option>{people.map((p) => <option key={p.id} value={p.id}>{p.full_name}</option>)}</select>
        <select name="action" aria-label={t("columnAction")} defaultValue={params.action ?? ""} className={`${inputClass} !w-auto`}><option value="">{t("allActions")}</option>{ACTIONS.map((a) => <option key={a} value={a}>{label("actions", a)}</option>)}</select>
        <select name="entity" aria-label={t("columnEntity")} defaultValue={params.entity ?? ""} className={`${inputClass} !w-auto`}><option value="">{t("allEntities")}</option>{ENTITIES.map((e) => <option key={e} value={e}>{label("entities", e)}</option>)}</select>
        <Button type="submit" tone="outline">{t("applyFilters")}</Button>
        {(params.action || params.entity || params.user) && <Link href="/dashboard/audit-log" className="flex h-10 items-center text-sm font-medium text-text-2 hover:text-text-1">{t("clearFilters")}</Link>}
      </form>
      <Card className="overflow-hidden">
        {items.length === 0 ? (
          <EmptyState icon={IconHistory} title={t("noEntries")} />
        ) : (
          <>
            <ul className="divide-y divide-border lg:hidden">
              {items.map((e) => (
                <li key={e.id} className="px-4 py-3.5 text-sm">
                  <div className="flex flex-wrap items-center justify-between gap-2"><Pill tone={toneOf(e.action)}>{label("actions", e.action)}</Pill><span className="text-xs tabular-nums text-text-3">{fmtDateTime(e.created_at)}</span></div>
                  <p className="mt-2 font-medium text-text-1">{e.user_full_name ?? t("systemUser")}</p>
                  <p className="text-text-2">{subject(e)}</p>
                  {details(e).map((line) => <p key={line} className="mt-0.5 break-words text-[13px] text-text-2">{line}</p>)}
                  {e.ip_address && <p className="mt-1 text-xs tabular-nums text-text-3">{t("columnIp")}: {e.ip_address}</p>}
                </li>
              ))}
            </ul>
            <table className="hidden w-full text-left text-sm lg:table">
              <thead className="border-b border-border bg-surface-alt/60 text-[13px] text-text-2">
                <tr>{["columnDate", "columnUser", "columnAction", "columnEntity", "columnDetails", "columnIp"].map((c) => <th key={c} className="px-4 py-3 font-medium">{t(c)}</th>)}</tr>
              </thead>
              <tbody className="divide-y divide-border">
                {items.map((e) => (
                  <tr key={e.id} className="align-top transition-colors hover:bg-surface-alt/60">
                    <td className="whitespace-nowrap px-4 py-3 tabular-nums text-text-2">{fmtDateTime(e.created_at)}</td>
                    <td className="px-4 py-3 font-medium text-text-1">{e.user_full_name ?? t("systemUser")}</td>
                    <td className="px-4 py-3"><Pill tone={toneOf(e.action)}>{label("actions", e.action)}</Pill></td>
                    <td className="px-4 py-3 text-text-2">{subject(e)}</td>
                    <td className="max-w-80 break-words px-4 py-3 text-[13px] text-text-2">{details(e).map((line) => <span key={line} className="block">{line}</span>)}</td>
                    <td className="whitespace-nowrap px-4 py-3 text-xs tabular-nums text-text-3" title={e.user_agent ?? undefined}>{e.ip_address ?? "–"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </>
        )}
      </Card>
      {pages > 1 && (
        <nav className="mt-4 flex items-center justify-center gap-4 text-sm text-text-2">
          {page > 1 ? <Link href={href(page - 1)} aria-label={t("prev")} className="flex h-11 w-11 items-center justify-center rounded-sm bg-surface shadow-sm transition-shadow hover:shadow-soft"><IconChevronLeft size={16} /></Link> : <span className="w-11" />}
          {t("pageOf", { current: page, total: pages })}
          {page < pages ? <Link href={href(page + 1)} aria-label={t("next")} className="flex h-11 w-11 items-center justify-center rounded-sm bg-surface shadow-sm transition-shadow hover:shadow-soft"><IconChevronRight size={16} /></Link> : <span className="w-11" />}
        </nav>
      )}
    </div>
  );
}
