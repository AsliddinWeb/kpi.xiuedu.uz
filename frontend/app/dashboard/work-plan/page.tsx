import { redirect } from "next/navigation";
import PlanView from "@/components/work-plan/PlanView";
import PlanTabs from "@/components/work-plan/PlanTabs";
import StartPlan from "@/components/work-plan/StartPlan";
import { getMe } from "@/lib/auth";
import { apiGet } from "@/lib/server";
import type { Badges } from "@/lib/types";
import { lastEvent, type Catalog, type WorkPlan } from "@/lib/workPlans";

export default async function WorkPlanPage({ searchParams }: { searchParams: Promise<{ mine?: string }> }) {
  const [me, { mine }] = await Promise.all([getMe(), searchParams]);
  if (!me?.capabilities.can_teach) redirect("/dashboard/work-plan/team");
  const leads = me.capabilities.has_team || me.capabilities.can_monitor;
  const [plan, catalog, badges] = await Promise.all([
    apiGet<WorkPlan>("/work-plans/mine"),
    apiGet<Catalog>("/work-plans/catalog"),
    leads ? apiGet<Badges>("/notifications/badges") : null,
  ]);
  const ownWork = plan?.status === "returned" || (plan?.status === "approved" && lastEvent(plan, "report_returned", "reported")?.action === "report_returned");
  const waiting = Math.max(0, (badges?.plans ?? 0) - (ownWork ? 1 : 0));
  // Rahbarni xodimlar rejasi kutayotgan bo'lsa, menyudagi son aynan o'sha ro'yxatga olib boradi.
  if (waiting > 0 && !ownWork && !mine) redirect("/dashboard/work-plan/team");
  return (
    <div>
      {leads && <PlanTabs active="mine" waiting={waiting} />}
      {plan && catalog ? <PlanView key={plan.id} initial={plan} catalog={catalog} /> : <StartPlan />}
    </div>
  );
}
