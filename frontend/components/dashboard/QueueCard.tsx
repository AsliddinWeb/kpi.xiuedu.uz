import { useTranslations } from "next-intl";
import Link from "next/link";
import { IconChevronRight } from "@/components/icons";
import { Card, IconTile } from "@/components/ui/kit";
import { fmtDateTime } from "@/lib/format";
import { CATEGORY_ICON, categoryColor, tone } from "@/lib/tones";
import type { Ariza } from "@/lib/types";

/** Mas'ul yoki ball qo'yuvchining bosh sahifasi: navbatning boshidagi (eng ko'p kutgan) hujjatlar. */
export default function QueueCard({ mode, total, items }: { mode: "review" | "score"; total: number; items: Ariza[] }) {
  const t = useTranslations("home2");
  const path = mode === "review" ? "/dashboard/review" : "/dashboard/scoring";
  return (
    <Card className="overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 px-6 pb-2 pt-5">
        <h2 className="text-base font-bold tracking-tight text-text-1">{t(mode === "review" ? "queueReview" : "queueScore")}</h2>
        {total > items.length && <Link href={path} className="-my-2 flex h-10 items-center text-sm font-semibold text-accent hover:underline">{t("queueAll", { n: total })}</Link>}
      </div>
        <ul className="rise-list px-3 pb-3">
          {items.map((a, i) => (
            <li key={a.id} style={{ "--i": i } as React.CSSProperties}>
              <Link href={`${path}?ariza=${a.id}`} style={tone(categoryColor(a.category_code))} className="group flex items-center gap-3.5 rounded px-3 py-2.5 transition-colors hover:bg-surface-alt">
                <IconTile icon={CATEGORY_ICON[a.category_code ?? "methodical"]} size={38} />
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm font-semibold text-text-1">{a.title}</span>
                  <span className="block truncate text-[13px] text-text-2">{a.user_full_name}</span>
                  <span className="text-xs text-text-3">{fmtDateTime(a.submitted_at)}</span>
                </span>
                <IconChevronRight size={16} className="text-text-3 transition-transform duration-300 group-hover:translate-x-1" />
              </Link>
            </li>
          ))}
        </ul>
    </Card>
  );
}
