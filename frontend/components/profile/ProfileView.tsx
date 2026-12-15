"use client";

import { IconDeviceDesktop, IconShieldCheck, IconShieldOff } from "@/components/icons";
import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import Button from "@/components/ui/Button";
import CodeInput from "@/components/ui/CodeInput";
import { Avatar, Card, PageHeader, Pill } from "@/components/ui/kit";
import Overlay from "@/components/ui/Overlay";
import { useToast } from "@/components/ui/Toast";
import type { Me } from "@/lib/auth";
import { api } from "@/lib/client";
import { roleKey } from "@/lib/roles";
import { fmtDateTime } from "@/lib/format";
import PasswordForm from "./PasswordForm";
import TotpSetup from "./TotpSetup";

type Session = { id: string; ip_address: string | null; user_agent: string | null; created_at: string; last_seen_at: string; is_current: boolean };

function device(userAgent: string | null): string {
  if (!userAgent) return "–";
  const browser = /Edg\//.test(userAgent) ? "Edge" : /OPR\//.test(userAgent) ? "Opera" : /Chrome\//.test(userAgent) ? "Chrome" : /Firefox\//.test(userAgent) ? "Firefox" : /Safari\//.test(userAgent) ? "Safari" : userAgent.slice(0, 24);
  const os = /Android/.test(userAgent) ? "Android" : /iPhone|iPad/.test(userAgent) ? "iOS" : /Windows/.test(userAgent) ? "Windows" : /Mac OS/.test(userAgent) ? "macOS" : /Linux/.test(userAgent) ? "Linux" : "";
  return [browser, os].filter(Boolean).join(", ");
}

export default function ProfileView({ user }: { user: Me }) {
  const t = useTranslations("profile");
  const tr = useTranslations("roles");
  const router = useRouter();
  const toast = useToast();
  const [sessions, setSessions] = useState<Session[] | null>(null);
  const [dialog, setDialog] = useState<"enable" | "disable" | null>(null);
  const [allSessions, setAllSessions] = useState(false);
  const [code, setCode] = useState("");

  const load = useCallback(() => api<Session[]>("/auth/sessions").then(setSessions).catch(toast.fail), [toast]);
  useEffect(() => {
    void load();
  }, [load]);

  async function revokeOthers() {
    try {
      await api("/auth/sessions/revoke-others", { method: "POST" });
      toast.ok(t("sessionsRevoked"));
      await load();
    } catch (error) {
      toast.fail(error);
    }
  }

  async function disable(value: string) {
    try {
      await api("/auth/totp/disable", { method: "POST", json: { code: value } });
      toast.ok(t("totpDisabled"));
      setDialog(null);
      router.refresh();
    } catch (error) {
      toast.fail(error);
    }
    setCode("");
  }

  const rows: [string, string | null][] = [
    ["Email", user.email],
    [t("department"), user.hemis_department_name],
    [t("position"), user.hemis_staff_position_name],
    [t("degree"), user.hemis_academic_degree_name],
    [t("rank"), user.hemis_academic_rank_name],
    [t("employeeNumber"), user.hemis_employee_id_number],
  ];

  return (
    <div className="animate-fade-up">
      <PageHeader title={t("heading")} />
      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,22rem)_minmax(0,1fr)]">
        <Card className="p-5">
          <div className="flex items-center gap-3.5">
            <Avatar name={user.full_name} src={user.photo_url} size={56} />
            <div className="min-w-0">
              <p className="font-semibold leading-snug text-text-1">{user.full_name}</p>
              <p className="text-sm text-text-2">{tr(roleKey(user))}</p>
            </div>
          </div>
          <dl className="mt-5 space-y-3 border-t border-border pt-4 text-sm">
            {rows.filter(([, value]) => value).map(([label, value]) => (
              <div key={label}>
                <dt className="text-xs text-text-3">{label}</dt>
                <dd className="break-words text-text-1">{value}</dd>
              </div>
            ))}
          </dl>
          {user.auth_provider === "hemis" && <p className="mt-4 text-xs text-text-3">{t("hemisNote")}</p>}
        </Card>

        <div className="space-y-5">
          <Card className="flex flex-wrap items-center justify-between gap-4 p-5">
            <div className="min-w-0 flex-1 basis-72">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-base font-bold tracking-tight text-text-1">{t("totpTitle")}</h2>
                {user.totp_enabled ? (
                  <Pill tone="success" icon={IconShieldCheck}>{t("on")}</Pill>
                ) : (
                  <Pill tone="warning" icon={IconShieldOff}>{t("off")}</Pill>
                )}
              </div>
              <p className="mt-1 text-sm text-text-2">{t("totpHint")}</p>
            </div>
            {user.totp_enabled ? (
              <Button tone="danger-ghost" onClick={() => setDialog("disable")}>{t("totpDisable")}</Button>
            ) : (
              <Button onClick={() => setDialog("enable")}>{t("totpEnable")}</Button>
            )}
          </Card>

          {user.auth_provider === "local" && (
            <Card className="p-5">
              <h2 className="mb-4 text-base font-bold tracking-tight text-text-1">{t("passwordSection")}</h2>
              <div className="max-w-sm">
                <PasswordForm onDone={load} />
              </div>
            </Card>
          )}

          <Card>
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border px-5 py-4">
              <h2 className="text-base font-bold tracking-tight text-text-1">{t("sessionsTitle")}</h2>
              {sessions && sessions.length > 1 && (
                <Button tone="outline" size="sm" onClick={revokeOthers}>{t("revokeOthers")}</Button>
              )}
            </div>
            <ul className="divide-y divide-border">
              {sessions === null ? (
                <li className="p-5"><div className="skeleton h-10" /></li>
              ) : (
                (allSessions ? sessions : sessions.slice(0, 5)).map((s) => (
                  <li key={s.id} className="flex items-center gap-3 px-5 py-3.5">
                    <IconDeviceDesktop size={20} className="shrink-0 text-text-3" />
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-medium text-text-1">{device(s.user_agent)}</p>
                      <p className="text-xs text-text-3">{s.ip_address}, {t("lastSeen", { time: fmtDateTime(s.last_seen_at) })}</p>
                    </div>
                    {s.is_current && <Pill tone="accent">{t("thisDevice")}</Pill>}
                  </li>
                ))
              )}
            </ul>
            {sessions && sessions.length > 5 && !allSessions && <div className="border-t border-border p-2 text-center"><Button tone="ghost" size="sm" onClick={() => setAllSessions(true)}>{t("allSessions", { n: sessions.length })}</Button></div>}
          </Card>
        </div>
      </div>

      {dialog === "enable" && (
        <Overlay title={t("totpTitle")} variant="dialog" onClose={() => setDialog(null)}>
          <TotpSetup
            onDone={() => {
              setDialog(null);
              router.refresh();
            }}
          />
        </Overlay>
      )}
      {dialog === "disable" && (
        <Overlay title={t("totpDisable")} variant="dialog" onClose={() => setDialog(null)}>
          <p className="mb-4 text-sm text-text-2">{t("totpDisableHint")}</p>
          <CodeInput value={code} onChange={setCode} onComplete={disable} label={t("totpCode")} />
        </Overlay>
      )}
    </div>
  );
}
