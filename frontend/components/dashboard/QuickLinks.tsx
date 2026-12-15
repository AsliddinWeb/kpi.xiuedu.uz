import { useTranslations } from "next-intl";
import Link from "next/link";
import { IconChevronRight } from "@/components/icons";
import { IconTile } from "@/components/ui/kit";
import { visibleNavItems, type Viewer } from "./nav-items";

const COLORS = ["methodical", "science", "international", "social", "leadership"];

/** O'zining KPI'si ham, jamoasi ham bo'lmagan xodimning bosh sahifasi: vazifasiga tegishli bo'limlar. */
export default function QuickLinks({ viewer }: { viewer: Viewer }) {
  const t = useTranslations("nav");
  return (
    <ul className="rise-list grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
      {visibleNavItems(viewer).filter((item) => item.group !== "main").slice(0, 6).map(({ key, href, icon }, i) => (
        <li key={key} style={{ "--i": i } as React.CSSProperties}>
          <Link href={href} className="group lift flex items-center gap-4 rounded-lg bg-surface p-5 shadow-soft">
            <IconTile icon={icon} color={`var(--c-${COLORS[i % COLORS.length]})`} size={50} />
            <span className="min-w-0 flex-1 text-base font-bold tracking-tight text-text-1">{t(key)}</span>
            <IconChevronRight size={16} className="text-text-3 transition-transform duration-300 group-hover:translate-x-1" />
          </Link>
        </li>
      ))}
    </ul>
  );
}
