import { getTranslations } from "next-intl/server";
import Link from "next/link";
import { IconMapQuestion } from "@/components/icons";
import { Card, EmptyState } from "@/components/ui/kit";

/** Tizim ichidagi topilmagan sahifa: menyu joyida qoladi. */
export default async function NotFound() {
  const t = await getTranslations("errorPage");
  return (
    <Card>
      <EmptyState icon={IconMapQuestion} title={t("notFound")} hint={t("notFoundHint")}>
        <Link href="/dashboard" className="inline-flex h-11 items-center rounded-sm bg-accent px-5 text-sm font-semibold text-white transition hover:brightness-110 dark:text-[#0e0c18]">{t("home")}</Link>
      </EmptyState>
    </Card>
  );
}
