"use client";

import { useTranslations } from "next-intl";
import { fmtDateTime } from "@/lib/format";

/** "5 daqiqa oldin"; bir haftadan eskisi to'liq sana bilan. Faqat brauzerda ochilgan ro'yxatlarda ishlatiladi. */
export default function TimeAgo({ iso, className }: { iso: string; locale?: string; className?: string }) {
  const t = useTranslations("ui");
  const minutes = Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 60_000));
  const text =
    minutes < 1 ? t("justNow")
    : minutes < 60 ? t("minutesAgo", { n: minutes })
    : minutes < 1440 ? t("hoursAgo", { n: Math.floor(minutes / 60) })
    : minutes < 10080 ? t("daysAgo", { n: Math.floor(minutes / 1440) })
    : fmtDateTime(iso);
  return <time dateTime={iso} title={fmtDateTime(iso)} className={className} suppressHydrationWarning>{text}</time>;
}
