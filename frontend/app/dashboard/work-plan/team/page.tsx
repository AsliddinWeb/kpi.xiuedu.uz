import { getTranslations } from "next-intl/server";
import { redirect } from "next/navigation";
import { PageHeader } from "@/components/ui/kit";
import PlanTabs from "@/components/work-plan/PlanTabs";
import TeamPlans from "@/components/work-plan/TeamPlans";
import { getMe } from "@/lib/auth";
import { currentAcademicYear } from "@/lib/format";
import { apiGet } from "@/lib/server";
import type { PlanRow } from "@/lib/workPlans";

export default async function TeamPlansPage() {
  const [me, t] = await Promise.all([getMe(), getTranslations("workPlan")]);
  if (!me?.capabilities.has_team && !me?.capabilities.can_monitor) redirect("/dashboard");
  const rows = (await apiGet<PlanRow[]>("/work-plans")) ?? [];
  return (
    <div>
      {me.capabilities.can_teach && <PlanTabs active="team" waiting={rows.filter((r) => r.waiting).length} />}
      <PageHeader title={t("teamHeading")} hint={t("teamHint", { period: currentAcademicYear() })} />
      <TeamPlans initial={rows} />
    </div>
  );
}
