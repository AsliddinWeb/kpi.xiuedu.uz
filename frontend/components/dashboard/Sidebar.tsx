"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { IconChevronsLeft } from "@/components/icons";
import { useBadges } from "@/components/live/LiveProvider";
import { useActiveBox } from "@/components/ui/useActiveBox";
import { groupedNavItems, isNavItemActive, type Viewer } from "./nav-items";

export default function Sidebar({
  viewer,
  collapsed,
  onToggle,
  brandName,
  brandLogoUrl,
}: {
  viewer: Viewer;
  collapsed: boolean;
  onToggle: () => void;
  brandName: string;
  brandLogoUrl: string | null;
}) {
  const t = useTranslations("nav");
  const tc = useTranslations("topbar");
  const pathname = usePathname();
  const groups = groupedNavItems(viewer);
  const { badges } = useBadges();
  const [nav, box] = useActiveBox<HTMLElement>(`${pathname}:${collapsed}`);

  const labelClass = `transition-opacity ${collapsed ? "opacity-0 duration-100" : "opacity-100 duration-200 delay-150"}`;
  const toggleLabel = collapsed ? tc("expandSidebar") : tc("collapseSidebar");

  return (
    <aside
      className="ink-panel no-print z-20 hidden flex-col rounded-lg shadow-lift transition-[width] duration-300 lg:!fixed lg:inset-y-3 lg:left-3 lg:flex"
      style={{ width: collapsed ? "4.75rem" : "16rem" }}
    >
      <div className="flex items-center gap-3 px-[1.125rem] pb-3 pt-5">
        {brandLogoUrl ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={brandLogoUrl} alt="" className="h-10 w-10 shrink-0 rounded-[13px] bg-white object-contain p-0.5" />
        ) : (
          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-[13px] bg-white/15 font-bold text-white">{brandName.charAt(0).toUpperCase()}</span>
        )}
        <span className={`min-w-0 flex-1 truncate whitespace-nowrap text-base font-bold tracking-tight text-white ${labelClass}`}>{brandName}</span>
      </div>

      <nav ref={nav} className="relative flex flex-1 flex-col gap-3 overflow-y-auto overflow-x-hidden px-3 pb-3 [scrollbar-width:none]">
        {box && (
          <span aria-hidden className="absolute left-0 top-0 rounded-[13px] bg-sidebar-active shadow-[inset_0_1px_0_rgba(255,255,255,0.14)] transition-[transform,width] duration-500" style={box}>
            <span className="absolute -left-3 top-1/2 h-6 w-1 -translate-y-1/2 rounded-r-full bg-sidebar-accent" />
          </span>
        )}
        {groups.map(({ group, items }) => (
          <div key={group} className="flex flex-col gap-0.5">
            {group !== "main" && (
              <span className={`whitespace-nowrap px-3 pb-1 pt-2 text-xs font-medium text-sidebar-text/70 ${labelClass}`}>{t(`groups.${group}`)}</span>
            )}
            {items.map(({ key, href, icon: Icon, badge: badgeKey }) => {
              const active = isNavItemActive(pathname, href);
              const badge = badgeKey ? badges[badgeKey] : 0;
              return (
                <Link
                  key={key}
                  href={href}
                  data-active={active}
                  aria-current={active ? "page" : undefined}
                  title={collapsed ? `${t(key)}${badge ? ` (${badge})` : ""}` : undefined}
                  className={`group relative flex h-11 items-center gap-3 rounded-[13px] px-[0.9rem] text-sm font-medium outline-none transition-colors duration-200 focus-visible:ring-2 focus-visible:ring-sidebar-accent ${
                    active ? `text-white ${box ? "" : "bg-sidebar-active"}` : "text-sidebar-text hover:bg-sidebar-hover hover:text-white"
                  }`}
                >
                  <span className="relative shrink-0">
                    <Icon size={23} className={`transition-[color,transform] duration-300 group-hover:scale-110 ${active ? "text-sidebar-accent" : ""}`} />
                    {!!badge && collapsed && <span className="pop absolute -right-1 -top-1 h-2.5 w-2.5 rounded-full bg-sidebar-accent ring-2 ring-sidebar-bg" />}
                  </span>
                  <span className={`min-w-0 flex-1 truncate whitespace-nowrap ${labelClass}`}>{t(key)}</span>
                  {!!badge && !collapsed && (
                    <span key={badge} className="pop flex h-[22px] min-w-[22px] shrink-0 items-center justify-center rounded-full bg-sidebar-accent px-1.5 text-xs font-bold text-[#2b1c05]">
                      {badge > 99 ? "99+" : badge}
                    </span>
                  )}
                </Link>
              );
            })}
          </div>
        ))}
      </nav>

      <button
        type="button"
        onClick={onToggle}
        title={toggleLabel}
        aria-label={toggleLabel}
        className="m-3 mt-0 flex h-11 items-center gap-3 rounded-[13px] px-[0.9rem] text-sm font-medium text-sidebar-text outline-none transition-colors hover:bg-sidebar-hover hover:text-white focus-visible:ring-2 focus-visible:ring-sidebar-accent"
      >
        <IconChevronsLeft size={18} className={`mx-[2.5px] shrink-0 transition-transform duration-500 ${collapsed ? "rotate-180" : ""}`} />
        <span className={`truncate whitespace-nowrap ${labelClass}`}>{tc("collapseSidebar")}</span>
      </button>
    </aside>
  );
}
