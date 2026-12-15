import { getLocale, getTranslations } from "next-intl/server";
import { headers } from "next/headers";
import { redirect } from "next/navigation";
import type { ReactNode } from "react";
import Breadcrumb from "@/components/dashboard/Breadcrumb";
import DashboardShell from "@/components/dashboard/DashboardShell";
import Topbar from "@/components/dashboard/Topbar";
import SecurityGate from "@/components/profile/SecurityGate";
import { getMe } from "@/lib/auth";
import { getCompanySettings } from "@/lib/company";
import { currentAcademicYear } from "@/lib/format";
import { apiGet } from "@/lib/server";
import { getSetupStatus } from "@/lib/setup";
import { resolveTheme } from "@/lib/theme";
import type { Badges } from "@/lib/types";

export default async function DashboardLayout({ children }: { children: ReactNode }) {
  const [locale, user] = await Promise.all([getLocale(), getMe()]);
  if (!user) {
    const path = (await headers()).get("x-pathname") ?? "/dashboard";
    redirect(`/session?next=${encodeURIComponent(path)}`);
  }

  // Vaqtinchalik parol almashtirilmaguncha / majburiy 2FA yoqilmaguncha boshqa hech narsa ochilmaydi (API ham 403 beradi).
  const caps = user.capabilities;
  if (caps.must_change_password || caps.must_setup_totp) {
    return <SecurityGate mustChangePassword={caps.must_change_password} />;
  }

  const [setup, theme, company, badges, t] = await Promise.all([
    getSetupStatus(locale),
    resolveTheme(user),
    getCompanySettings(locale),
    apiGet<Badges>("/notifications/badges"),
    getTranslations("ui"),
  ]);
  if (!setup.setup_completed && caps.is_admin) redirect("/setup");

  const brandName = company?.name ?? "KPI";
  return (
    <DashboardShell
      viewer={{ role: user.role, caps }}
      initialCollapsed={user.sidebar_collapsed}
      brandName={brandName}
      brandLogoUrl={company?.logo_url ?? null}
      badges={badges}
      topbar={
        <Topbar
          user={user}
          isAdmin={caps.is_admin}
          theme={theme}
          brandName={brandName}
          brandLogoUrl={company?.logo_url ?? null}
          periodLabel={t("academicYear", { period: currentAcademicYear() })}
        />
      }
    >
      <main className="mx-auto max-w-[1400px] p-4 lg:p-8 print:p-0">
        <Breadcrumb viewer={{ role: user.role, caps }} />
        {children}
      </main>
    </DashboardShell>
  );
}
