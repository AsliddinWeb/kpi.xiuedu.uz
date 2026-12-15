import { IconClipboardCheck, IconRefresh, IconShieldLock } from "@/components/icons";
import { getLocale, getTranslations } from "next-intl/server";
import { BrandMark } from "@/components/home/PublicHome";
import { IconTile } from "@/components/ui/kit";
import TopRightControls from "@/components/TopRightControls";
import { getCompanySettings } from "@/lib/company";
import type { Theme } from "@/lib/theme-config";

export default async function AuthShell({ theme, authenticated, children }: { theme: Theme; authenticated: boolean; children: React.ReactNode }) {
  const [locale, t, th, td] = await Promise.all([getLocale(), getTranslations("authShell"), getTranslations("home"), getTranslations("doc")]);
  const company = await getCompanySettings(locale);
  const name = company?.name ?? th("brand");
  const points = [
    { icon: IconRefresh, text: t("hemis"), color: "var(--c-international)" },
    { icon: IconClipboardCheck, text: t("nizom"), color: "var(--c-methodical)" },
    { icon: IconShieldLock, text: t("security"), color: "var(--c-leadership)" },
  ];
  return (
    <div className="flex min-h-screen bg-bg">
      <aside className="ink-panel dark m-3 hidden w-[46%] max-w-[640px] shrink-0 flex-col justify-between rounded-xl p-11 lg:flex">
        <BrandMark company={company} name={name} />
        <div className="page-enter">
          <div>
            <h2 className="text-balance text-[2.6rem] font-extrabold leading-[1.08] tracking-[-0.04em] text-white">{t("tagline")}</h2>
            <ul className="mt-10 space-y-5 text-[15px] leading-relaxed text-white/80">
              {points.map(({ icon, text, color }) => <li key={text} className="flex items-center gap-4"><IconTile icon={icon} color={color} size={46} />{text}</li>)}
            </ul>
          </div>
        </div>
        <p className="text-sm text-white/60">© {new Date().getFullYear()} {td("org")}</p>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <div className="flex items-center justify-between gap-3 px-5 py-4 lg:justify-end">
          <span className="min-w-0 text-text-1 lg:hidden"><BrandMark company={company} name={name} /></span>
          <TopRightControls theme={theme} authenticated={authenticated} className="flex shrink-0 items-center gap-1" />
        </div>
        <main className="flex flex-1 items-center justify-center px-4 pb-16 pt-4">{children}</main>
      </div>
    </div>
  );
}
