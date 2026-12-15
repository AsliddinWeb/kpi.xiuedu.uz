"use client";

import { IconDots, type Icon } from "@/components/icons";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { useBadges } from "@/components/live/LiveProvider";
import { isNavItemActive, visibleNavItems, type Viewer } from "./nav-items";

const MAIN_COUNT = 4;

function NavIcon({ icon: IconCmp, count, dot }: { icon: Icon; count?: number; dot?: boolean }) {
  return (
    <span className="relative">
      <IconCmp size={24} />
      {!!count && <span className="absolute -right-2 -top-1.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-sidebar-accent px-1 text-[10px] font-bold leading-none text-[#2b1c05]">{count > 99 ? "99+" : count}</span>}
      {dot && <span className="absolute -right-1 -top-0.5 h-2 w-2 rounded-full bg-sidebar-accent" />}
    </span>
  );
}

/** Telefondagi menyu: pastda suzib turadigan to'q panel, qolgan bo'limlar uning ustida ochiladi. */
export default function MobileTabBar({ viewer }: { viewer: Viewer }) {
  const t = useTranslations("nav");
  const short = useTranslations("navShort");
  const tc = useTranslations("topbar");
  const pathname = usePathname();
  const [moreOpen, setMoreOpen] = useState(false);
  const { badges } = useBadges();

  useEffect(() => {
    if (!moreOpen) return;
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && setMoreOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [moreOpen]);

  // Yuqorida qo'ng'iroqcha turibdi: bildirishnomalar pastki asosiy to'rttalikdan joy olmaydi.
  const all = visibleNavItems(viewer);
  const items = [...all.filter((i) => i.key !== "notifications"), ...all.filter((i) => i.key === "notifications")];
  const showMore = items.length > MAIN_COUNT + 1;
  const mainItems = showMore ? items.slice(0, MAIN_COUNT) : items;
  const overflowItems = showMore ? items.slice(MAIN_COUNT) : [];
  const moreActive = moreOpen || overflowItems.some((item) => isNavItemActive(pathname, item.href));
  const tab = (active: boolean) =>
    `group flex min-w-0 flex-1 flex-col items-center gap-1 rounded-[18px] py-2 text-[11px] font-semibold outline-none transition-colors duration-300 focus-visible:ring-2 focus-visible:ring-sidebar-accent ${active ? "bg-white/10 text-sidebar-accent" : "text-white/70"}`;

  return (
    <div className="no-print lg:hidden">
      {moreOpen && <button type="button" aria-label={tc("more")} onClick={() => setMoreOpen(false)} className="fixed inset-0 z-30 bg-black/40" />}

      <nav className="ink-panel dark fixed inset-x-3 bottom-[calc(0.75rem+env(safe-area-inset-bottom))] z-40 rounded-xl p-1.5 shadow-lift" style={{ position: "fixed" }}>
        <div className="reveal" data-open={moreOpen}>
          <div>
            <div className="grid grid-cols-3 gap-1 pb-2 pt-1">
              {overflowItems.map(({ key, href, icon, badge }) => (
                <Link key={key} href={href} tabIndex={moreOpen ? undefined : -1} onClick={() => setMoreOpen(false)} className={`${tab(isNavItemActive(pathname, href))} px-1.5 !py-3`}>
                  <NavIcon icon={icon} count={badge && badges[badge]} />
                  <span className="text-center leading-tight">{t(key)}</span>
                </Link>
              ))}
            </div>
          </div>
        </div>
        <div className="flex items-stretch gap-0.5">
          {mainItems.map(({ key, href, icon, badge }) => (
            <Link key={key} href={href} onClick={() => setMoreOpen(false)} className={tab(isNavItemActive(pathname, href))}>
              <NavIcon icon={icon} count={badge && badges[badge]} />
              <span className="max-w-full truncate px-1">{short.has(key) ? short(key) : t(key)}</span>
            </Link>
          ))}
          {showMore && (
            <button type="button" aria-expanded={moreOpen} onClick={() => setMoreOpen((v) => !v)} className={tab(moreActive)}>
              <NavIcon icon={IconDots} dot={!moreOpen && overflowItems.some((item) => item.badge && badges[item.badge] > 0)} />
              <span>{tc("more")}</span>
            </button>
          )}
        </div>
      </nav>
    </div>
  );
}
