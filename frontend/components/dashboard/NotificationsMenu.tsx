"use client";

import { IconBell } from "@/components/icons";
import { useLocale, useTranslations } from "next-intl";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { useBadges, useLiveReload } from "@/components/live/LiveProvider";
import TimeAgo from "@/components/ui/TimeAgo";
import { api } from "@/lib/client";
import { tone } from "@/lib/tones";
import { GROUP_STYLE, useNotificationText } from "@/components/notifications/kinds";
import { IconTile, Pill } from "@/components/ui/kit";
import type { AppNotification, NotificationPage } from "@/lib/types";

export default function NotificationsMenu() {
  const t = useTranslations("notif");
  const tp = useTranslations("notifPage");
  const text = useNotificationText();
  const locale = useLocale();
  const { badges, pull } = useBadges();
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<AppNotification[] | null>(null);
  const container = useRef<HTMLDivElement>(null);

  const load = useCallback(async () => {
    setItems((await api<NotificationPage>("/notifications?limit=12").catch(() => null))?.items ?? []);
  }, []);

  useLiveReload(() => {
    if (open) void load();
  });

  useEffect(() => {
    if (!open) return;
    const onDown = (event: MouseEvent) => {
      if (!container.current?.contains(event.target as Node)) setOpen(false);
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      setOpen(false);
      container.current?.querySelector("button")?.focus();
    };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  function toggle() {
    setOpen(!open);
    if (!open) void load();
  }

  async function read(ids?: number[]) {
    setItems((now) => now?.map((n) => (!ids || ids.includes(n.id) ? { ...n, is_read: true } : n)) ?? null);
    await api("/notifications/read", { method: "POST", json: ids ? { ids } : {} }).catch(() => {});
    void pull();
  }

  return (
    <div className="relative" ref={container}>
      <button
        type="button"
        onClick={toggle}
        aria-haspopup="true"
        aria-expanded={open}
        aria-label={badges.unread ? t("headingCount", { n: badges.unread }) : t("heading")}
        className="group relative flex h-10 w-10 items-center justify-center rounded-full text-text-2 transition-colors hover:bg-surface-alt hover:text-text-1"
      >
        <IconBell size={22} />
        {badges.unread > 0 && (
          <span key={badges.unread} className="absolute right-0.5 top-0.5 flex h-4 min-w-4 pop items-center justify-center rounded-full bg-danger px-1 text-[10px] font-bold leading-none text-white dark:text-[#0e0c18]">
            {badges.unread > 99 ? "99+" : badges.unread}
          </span>
        )}
      </button>

      {open && (
        <div className="fixed inset-x-3 top-16 z-30 mt-1 animate-dialog overflow-hidden rounded-lg bg-surface shadow-lg sm:absolute sm:inset-x-auto sm:right-0 sm:top-full sm:mt-2 sm:w-96">
          <div className="flex items-center justify-between gap-2 border-b border-border px-4 py-2.5">
            <p className="text-sm font-bold text-text-1">{t("heading")}</p>
            {badges.unread > 0 && <button type="button" onClick={() => read()} className="rounded-sm px-2 py-1.5 text-[13px] font-semibold text-accent outline-none hover:bg-accent-soft focus-visible:ring-2 focus-visible:ring-accent">{tp("readAll")}</button>}
          </div>
          <ul className="max-h-[60vh] overflow-y-auto">
            {items === null ? (
              [1, 2, 3].map((i) => <li key={i} className="px-4 py-3"><div className="skeleton h-9" /></li>)
            ) : items.length === 0 ? (
              <li className="px-6 py-10 text-center text-sm text-text-2">{t("empty")}</li>
            ) : (
              items.map((n) => {
                const body = (
                  <>
                    <IconTile icon={GROUP_STYLE[n.group].icon} size={34} />
                    <span className="min-w-0">
                      <span className={`line-clamp-3 text-sm ${n.is_read ? "text-text-2" : "font-semibold text-text-1"}`}>{text(n)}</span>
                      <span className="mt-1 flex flex-wrap items-center gap-2"><TimeAgo iso={n.created_at} locale={locale} className="text-xs text-text-3" />{n.needs_action && <Pill tone="warning">{tp("needsAction")}</Pill>}</span>
                    </span>
                  </>
                );
                return (
                  <li key={n.id} style={tone(GROUP_STYLE[n.group].color)} className={`border-b border-border last:border-0 ${n.is_read ? "" : "bg-tone/[0.06]"}`}>
                    {n.href ? (
                      <Link href={n.href} onClick={() => { setOpen(false); if (!n.is_read) void read([n.id]); }} className="group flex gap-3 px-4 py-3 transition-colors hover:bg-surface-alt">{body}</Link>
                    ) : (
                      <div className="flex gap-3 px-4 py-3">{body}</div>
                    )}
                  </li>
                );
              })
            )}
          </ul>
          <Link href="/dashboard/notifications" onClick={() => setOpen(false)} className="block border-t border-border px-4 py-3 text-center text-sm font-semibold text-accent outline-none hover:bg-surface-alt focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent">{tp("seeAll")}</Link>
        </div>
      )}
    </div>
  );
}
