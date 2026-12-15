"use client";

import { useTranslations } from "next-intl";
import { IconAward, IconFileDescription, IconFileText, IconFlag3, IconSettings, type Icon } from "@/components/icons";
import { fmtScore } from "@/lib/format";
import type { AppNotification, NotificationGroup } from "@/lib/types";

/** Har bo'lim o'z rangi va ikonida: ro'yxatga qaraganda nima haqidaligi darrov bilinadi. */
export const GROUP_STYLE: Record<NotificationGroup, { icon: Icon; color: string }> = {
  documents: { icon: IconFileText, color: "var(--c-methodical)" },
  scores: { icon: IconAward, color: "var(--c-international)" },
  plans: { icon: IconFlag3, color: "var(--c-leadership)" },
  acts: { icon: IconFileDescription, color: "var(--c-science)" },
  system: { icon: IconSettings, color: "var(--c-social)" },
};

export function useNotificationText() {
  const t = useTranslations("notif");
  const tc = useTranslations("category");
  const ts = useTranslations("slot");
  const tt = useTranslations("track");
  const tr = useTranslations("roles");
  const tg = useTranslations("governance");
  return (n: AppNotification): string => {
    const p = { ...n.params } as Record<string, string | number>;
    if (p.category) p.category = tc(String(p.category));
    if (p.slot) p.slot = ts(String(p.slot));
    if (p.slot && !p.title) p.title = p.slot; // akt hujjatga emas, tavsiya baliga tegishli
    if (p.track) p.track = tt(String(p.track));
    if (p.role) p.role = tr(String(p.role));
    if (p.stage && tg.has(`stageValues.${p.stage}`)) p.stage = tg(`stageValues.${p.stage}`);
    if (typeof p.score === "number") p.score = fmtScore(p.score);
    if (!p.title) delete p.title;
    // Matnda ishlatilgan barcha o'rinlar to'ldirilgan bo'lishi kerak.
    const filled = { name: "", title: t("untitled"), category: "", comment: "", score: "", number: "", slot: "", track: "", period: "", days: "", reason: "", stage: "", role: "", ...p };
    return t.has(n.kind) ? t(n.kind, filled) : n.kind;
  };
}
