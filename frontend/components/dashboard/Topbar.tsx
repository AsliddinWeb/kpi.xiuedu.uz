import Link from "next/link";
import { IconCalendarStats } from "@/components/icons";
import LanguageSwitcher from "@/components/LanguageSwitcher";
import ThemeToggle from "@/components/ThemeToggle";
import type { Theme } from "@/lib/theme-config";
import NotificationsMenu from "./NotificationsMenu";
import ProfileMenu from "./ProfileMenu";

export default function Topbar({
  user,
  isAdmin,
  theme,
  brandName,
  brandLogoUrl,
  periodLabel,
}: {
  user: { full_name: string; email: string; role: string; hemis_staff_position_name: string | null; };
  isAdmin: boolean;
  theme: Theme;
  brandName: string;
  brandLogoUrl: string | null;
  periodLabel: string;
}) {
  return (
    <header className="no-print sticky top-0 z-10 flex h-16 items-center gap-3 bg-surface-glass px-4 backdrop-blur-xl lg:px-8">
      <Link href="/dashboard" className="flex min-w-0 items-center gap-2.5 lg:hidden">
        {brandLogoUrl ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={brandLogoUrl} alt="" className="h-8 w-8 shrink-0 rounded-sm border border-border bg-white object-contain p-1" />
        ) : (
          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-sm bg-accent text-sm font-bold text-white">
            {brandName.charAt(0).toUpperCase()}
          </span>
        )}
        <span className="hidden truncate text-sm font-semibold text-text-1 sm:block">{brandName}</span>
      </Link>
      <p className="hidden items-center gap-2 text-sm font-semibold text-text-2 lg:flex"><IconCalendarStats size={19} className="text-accent" />{periodLabel}</p>

      <div className="ml-auto flex items-center gap-1">
        <LanguageSwitcher />
        <ThemeToggle theme={theme} authenticated />
        <NotificationsMenu />
        <div className="ml-1.5">
          <ProfileMenu user={user} isAdmin={isAdmin} />
        </div>
      </div>
    </header>
  );
}
