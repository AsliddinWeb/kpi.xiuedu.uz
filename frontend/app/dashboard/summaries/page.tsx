import { getTranslations } from "next-intl/server";
import { redirect } from "next/navigation";
import { isOversight } from "@/components/dashboard/nav-items";
import SummariesWorkspace from "@/components/summaries/SummariesWorkspace";
import { PageHeader } from "@/components/ui/kit";
import { getMe } from "@/lib/auth";
import { currentAcademicYear } from "@/lib/format";
import { apiGet } from "@/lib/server";
import { getSummaries } from "@/lib/summaries";
import type { TemplateSummary } from "@/lib/types";

export default async function SummariesPage() {
  const [me, t] = await Promise.all([getMe(), getTranslations("summaries")]);
  if (!me || !isOversight({ role: me.role, caps: me.capabilities })) redirect("/dashboard");
  const [summaries, templates] = await Promise.all([getSummaries(), apiGet<TemplateSummary[]>("/kpi-templates")]);
  const years = [...new Set([currentAcademicYear(), ...(templates ?? []).map((x) => x.academic_year)])].filter((y) => /^\d{4}-\d{4}$/.test(y)).sort().reverse();
  return (
    <div>
      <PageHeader title={t("heading")} hint={t("hint")} />
      <SummariesWorkspace initial={summaries} years={years} />
    </div>
  );
}
