import {
  IconBell,
  IconAward,
  IconBuildingSkyscraper,
  IconChartBar,
  IconChecklist,
  IconClipboardList,
  IconFileDescription,
  IconFileTypePdf,
  IconFlag3,
  IconGauge,
  IconHistory,
  IconLayoutDashboard,
  IconReportAnalytics,
  IconScale,
  IconSettings,
  IconStars,
  IconTrophy,
  IconUsers,
  type Icon,
} from "@/components/icons";
import type { Badges, Capabilities } from "@/lib/types";

export type NavGroup = "main" | "work" | "results" | "admin";
export type Viewer = { role: string; caps: Capabilities };

export type NavItem = {
  key: string;
  href: string;
  icon: Icon;
  group: NavGroup;
  show: (viewer: Viewer) => boolean;
  badge?: keyof Badges;
};

const RECTORATE = ["rector", "prorektor_birinchi", "prorektor_oquv", "prorektor_xalqaro"];
export const isOversight = ({ role, caps }: Viewer) => caps.is_admin || RECTORATE.includes(role);

/** Menyu rolga emas, odamning haqiqiy vazifalariga qarab yig'iladi: dars beradigan prorektorda ikkalasi ham chiqadi. */
export const NAV_ITEMS: readonly NavItem[] = [
  { key: "dashboard", href: "/dashboard", icon: IconLayoutDashboard, group: "main", show: () => true },
  { key: "notifications", href: "/dashboard/notifications", icon: IconBell, group: "main", show: () => true, badge: "unread" },
  { key: "myKpi", href: "/dashboard/my-kpi", icon: IconGauge, group: "work", show: ({ caps }) => caps.can_teach, badge: "returned" },
  { key: "workPlan", href: "/dashboard/work-plan", icon: IconFlag3, group: "work", show: ({ caps }) => caps.can_teach || caps.has_team || caps.can_monitor, badge: "plans" },
  { key: "review", href: "/dashboard/review", icon: IconChecklist, group: "work", show: ({ caps }) => caps.review_categories.length > 0, badge: "review" },
  { key: "scoring", href: "/dashboard/scoring", icon: IconAward, group: "work", show: ({ caps }) => caps.can_score, badge: "score" },
  { key: "recommendations", href: "/dashboard/recommendations", icon: IconStars, group: "work", show: ({ caps }) => !!caps.recommend_slot, badge: "recommend" },
  {
    key: "acts",
    href: "/dashboard/acts",
    icon: IconFileDescription,
    group: "work",
    show: ({ caps }) => caps.can_monitor || caps.can_teach || caps.review_categories.length > 0,
    badge: "acts",
  },
  { key: "templates", href: "/dashboard/templates", icon: IconClipboardList, group: "results", show: () => true },
  { key: "leaderboard", href: "/dashboard/leaderboard", icon: IconTrophy, group: "results", show: () => true },
  { key: "governance", href: "/dashboard/governance", icon: IconScale, group: "results", show: () => true },
  { key: "reports", href: "/dashboard/reports", icon: IconChartBar, group: "results", show: isOversight },
  { key: "councilReport", href: "/dashboard/council-report", icon: IconFileTypePdf, group: "results", show: ({ caps }) => caps.can_monitor },
  { key: "summaries", href: "/dashboard/summaries", icon: IconReportAnalytics, group: "results", show: isOversight },
  { key: "employees", href: "/dashboard/employees", icon: IconUsers, group: "admin", show: ({ caps }) => caps.can_monitor || caps.has_team },
  { key: "structure", href: "/dashboard/structure", icon: IconBuildingSkyscraper, group: "admin", show: ({ caps }) => caps.is_admin },
  { key: "auditLog", href: "/dashboard/audit-log", icon: IconHistory, group: "admin", show: isOversight },
  { key: "settings", href: "/dashboard/settings", icon: IconSettings, group: "admin", show: ({ caps }) => caps.is_admin },
];

const GROUPS: readonly NavGroup[] = ["main", "work", "results", "admin"];

/** O'zi dars bermaydigan rahbarda o'z rejasi yo'q: bo'lim "Ish rejalar" deb ataladi. */
export const visibleNavItems = (viewer: Viewer) =>
  NAV_ITEMS.filter((item) => item.show(viewer)).map((item) => (item.key === "workPlan" && !viewer.caps.can_teach ? { ...item, key: "teamPlans" } : item));

export function groupedNavItems(viewer: Viewer) {
  const visible = visibleNavItems(viewer);
  return GROUPS.map((group) => ({ group, items: visible.filter((item) => item.group === group) })).filter((g) => g.items.length > 0);
}

export function isNavItemActive(pathname: string, href: string): boolean {
  return pathname === href || (href !== "/dashboard" && pathname.startsWith(`${href}/`));
}
