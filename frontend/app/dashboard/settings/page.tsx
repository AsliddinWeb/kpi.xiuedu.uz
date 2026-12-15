import { getLocale, getTranslations } from "next-intl/server";
import { redirect } from "next/navigation";
import SettingsForm from "@/components/settings/SettingsForm";
import { PageHeader } from "@/components/ui/kit";
import { getMe } from "@/lib/auth";
import { getCompanySettings } from "@/lib/company";

export default async function SettingsPage() {
  const [me, locale, t] = await Promise.all([getMe(), getLocale(), getTranslations("settings")]);
  if (!me?.capabilities.is_admin) redirect("/dashboard");
  const company = await getCompanySettings(locale);
  return (
    <div>
      <PageHeader title={t("heading")} hint={t("hint")} />
      {company && <SettingsForm initial={company} />}
    </div>
  );
}
