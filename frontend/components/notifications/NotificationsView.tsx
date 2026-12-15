"use client";

import { useLocale, useTranslations } from "next-intl";
import Link from "next/link";
import { useState } from "react";
import { IconBell, IconCheck, IconChecklist, IconEyeOff } from "@/components/icons";
import { useBadges, useLiveReload } from "@/components/live/LiveProvider";
import Button from "@/components/ui/Button";
import { Card, EmptyState, IconTile, PageHeader, Pill } from "@/components/ui/kit";
import Segmented from "@/components/ui/Segmented";
import TimeAgo from "@/components/ui/TimeAgo";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/client";
import { fmtDate, tashkentToday } from "@/lib/format";
import { tone } from "@/lib/tones";
import { NOTIFICATION_GROUPS, type AppNotification, type NotificationGroup, type NotificationPage } from "@/lib/types";
import { GROUP_STYLE, useNotificationText } from "./kinds";

type Group = NotificationGroup | "all";

const dayOf = (iso: string) => new Date(new Date(iso).getTime() + 5 * 3600_000).toISOString().slice(0, 10);

export default function NotificationsView({ initial }: { initial: NotificationPage }) {
  const t = useTranslations("notifPage");
  const text = useNotificationText();
  const locale = useLocale();
  const toast = useToast();
  const { pull } = useBadges();
  const [page, setPage] = useState(initial);
  const [group, setGroup] = useState<Group>("all");
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [busy, setBusy] = useState(false);

  const query = (g: Group, unread: boolean, before?: number) =>
    api<NotificationPage>(`/notifications?limit=30&unread=${unread}${g === "all" ? "" : `&group=${g}`}${before ? `&before=${before}` : ""}`);

  async function load(g: Group, unread: boolean) {
    setGroup(g);
    setUnreadOnly(unread);
    try {
      setPage(await query(g, unread));
    } catch (error) {
      toast.fail(error);
    }
  }

  async function more() {
    setBusy(true);
    try {
      const next = await query(group, unreadOnly, page.items.at(-1)?.id);
      setPage((now) => ({ ...next, items: [...now.items, ...next.items] }));
    } catch (error) {
      toast.fail(error);
    }
    setBusy(false);
  }

  /** `unread` sonlari serverdan qayta olinadi, ro'yxat esa joyida qoladi: o'qilgan xabar ko'z oldidan yo'qolmasin. */
  async function mark(body: { ids?: number[]; group?: NotificationGroup; read: boolean }) {
    const hit = (n: AppNotification) => (body.ids ? body.ids.includes(n.id) : !body.group || n.group === body.group);
    setPage((now) => ({ ...now, items: now.items.map((n) => (hit(n) ? { ...n, is_read: body.read } : n)) }));
    try {
      await api("/notifications/read", { method: "POST", json: body });
      const { unread } = await api<NotificationPage>("/notifications?limit=1");
      setPage((now) => ({ ...now, unread }));
      void pull();
    } catch (error) {
      toast.fail(error);
      void load(group, unreadOnly);
    }
  }

  useLiveReload(() => {
    // Yuqoridagi yangi xabarlar qo'shiladi; pastga ochib borilgan ro'yxat yopilib qolmaydi.
    query(group, unreadOnly).then((fresh) => setPage((now) => {
      const known = new Map(fresh.items.map((n) => [n.id, n])); // boshqa oynada o'qilgani shu yerda ham ko'rinsin
      return { ...now, unread: fresh.unread, items: [...fresh.items.filter((n) => n.id > (now.items[0]?.id ?? 0)), ...now.items.map((n) => known.get(n.id) ?? n)] };
    })).catch(() => {});
  });

  const total = NOTIFICATION_GROUPS.reduce((n, g) => n + page.unread[g], 0);
  const inView = group === "all" ? total : page.unread[group];
  const today = tashkentToday();
  const yesterday = new Date(new Date(`${today}T00:00:00Z`).getTime() - 86_400_000).toISOString().slice(0, 10);
  const days = [...new Set(page.items.map((n) => dayOf(n.created_at)))];

  return (
    <div>
      <PageHeader title={t("heading")} hint={total ? t("unreadHint", { n: total }) : t("allRead")}>
        <Button tone="outline" icon={IconChecklist} disabled={!inView} onClick={() => mark(group === "all" ? { read: true } : { group, read: true })}>
          {group === "all" ? t("readAll") : t("readGroup", { group: t(`group.${group}`) })}
        </Button>
      </PageHeader>

      <ul className="mb-5 grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-6">
        {(["all", ...NOTIFICATION_GROUPS] as Group[]).map((g) => {
          const style = g === "all" ? { icon: IconBell, color: "var(--accent)" } : GROUP_STYLE[g];
          const n = g === "all" ? total : page.unread[g];
          return (
            <li key={g} style={tone(style.color)}>
              <button
                type="button"
                aria-pressed={group === g}
                onClick={() => load(g, unreadOnly)}
                className={`group flex h-full w-full items-center gap-3 rounded-lg p-3.5 text-left outline-none transition-[background-color,box-shadow] duration-200 focus-visible:ring-2 focus-visible:ring-accent ${group === g ? "bg-tone/10 shadow-sm ring-2 ring-tone/40" : "bg-surface shadow-soft hover:bg-surface-alt"}`}
              >
                <IconTile icon={style.icon} size={40} />
                <span className="min-w-0">
                  <span className="block text-[13px] font-semibold leading-tight text-text-1">{t(`group.${g}`)}</span>
                  <span className={`mt-0.5 block text-xs ${n ? "font-semibold text-tone" : "text-text-3"}`}>{n ? t("newCount", { n }) : t("noNew")}</span>
                </span>
              </button>
            </li>
          );
        })}
      </ul>

      <div className="mb-4">
        <Segmented
          label={t("show")}
          value={unreadOnly ? "unread" : "all"}
          onChange={(value) => load(group, value === "unread")}
          items={[{ value: "all", label: t("showAll") }, { value: "unread", label: t("showUnread"), count: inView }]}
        />
      </div>

      {page.items.length === 0 ? (
        <Card><EmptyState icon={IconBell} title={t(unreadOnly ? "emptyUnread" : "empty")} /></Card>
      ) : (
        <div className="space-y-5">
          {days.map((day) => (
            <section key={day}>
              <h2 className="mb-2 px-1 text-sm font-bold text-text-2">{day === today ? t("today") : day === yesterday ? t("yesterday") : fmtDate(day)}</h2>
              <Card className="overflow-hidden">
                <ul className="divide-y divide-border">
                  {page.items.filter((n) => dayOf(n.created_at) === day).map((n) => {
                    const { icon, color } = GROUP_STYLE[n.group];
                    const body = (
                      <>
                        <IconTile icon={icon} size={42} />
                        <span className="min-w-0 flex-1">
                          <span className={`block text-pretty break-words text-[15px] leading-snug ${n.is_read ? "text-text-2" : "font-semibold text-text-1"}`}>{text(n)}</span>
                          <span className="mt-1.5 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-xs text-text-3">
                            <span className="font-semibold text-tone">{t(`group.${n.group}`)}</span>
                            <TimeAgo iso={n.created_at} locale={locale} />
                            {n.needs_action && <Pill tone="warning">{t("needsAction")}</Pill>}
                          </span>
                        </span>
                      </>
                    );
                    return (
                      <li key={n.id} style={tone(color)} className={`relative flex items-start gap-2 pr-3 transition-colors ${n.is_read ? "" : "bg-tone/[0.06]"}`}>
                        {!n.is_read && <span aria-hidden className="absolute inset-y-3 left-0 w-1 rounded-r-full bg-tone" />}
                        {n.href ? (
                          <Link href={n.href} onClick={() => !n.is_read && void mark({ ids: [n.id], read: true })} className="group flex min-w-0 flex-1 items-start gap-3.5 px-5 py-4 outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent">{body}</Link>
                        ) : (
                          <div className="group flex min-w-0 flex-1 items-start gap-3.5 px-5 py-4">{body}</div>
                        )}
                        <button
                          type="button"
                          title={t(n.is_read ? "markUnread" : "markRead")}
                          aria-label={t(n.is_read ? "markUnread" : "markRead")}
                          onClick={() => mark({ ids: [n.id], read: !n.is_read })}
                          className={`mt-4 flex h-10 w-10 shrink-0 items-center justify-center rounded-sm outline-none transition-colors focus-visible:ring-2 focus-visible:ring-accent ${n.is_read ? "text-text-3 hover:bg-surface-alt hover:text-text-1" : "bg-tone/10 text-tone hover:bg-tone hover:text-white dark:hover:text-[#0e0c18]"}`}
                        >
                          {n.is_read ? <IconEyeOff size={18} /> : <IconCheck size={18} />}
                        </button>
                      </li>
                    );
                  })}
                </ul>
              </Card>
            </section>
          ))}
          {page.has_more && <div className="text-center"><Button tone="outline" busy={busy} onClick={more}>{t("more")}</Button></div>}
        </div>
      )}
    </div>
  );
}
