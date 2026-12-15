"use client";

import { IconPlugConnectedX } from "@/components/icons";
import { useTranslations } from "next-intl";
import Button from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/kit";

export default function DashboardError({ reset }: { error: Error; reset: () => void }) {
  const t = useTranslations("errorPage");
  return (
    <EmptyState icon={IconPlugConnectedX} title={t("failed")} hint={t("failedHint")}>
      <Button onClick={reset}>{t("retry")}</Button>
    </EmptyState>
  );
}
