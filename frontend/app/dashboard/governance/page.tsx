import GovernanceView from "@/components/governance/GovernanceView";
import { getMe } from "@/lib/auth";
import { getEmployees } from "@/lib/employees";
import { currentAcademicYear } from "@/lib/format";
import { getCorrectionPlans, getForceMajeure, getIncentives, type IncentiveRecommendation, type PeriodDeadline } from "@/lib/governance";
import { apiGet } from "@/lib/server";

export default async function GovernancePage() {
  const me = await getMe();
  if (!me) return null;
  const { is_admin: isAdmin, can_monitor: canReport } = me.capabilities;
  const [people, plans, force, incentives, recommended, deadline] = await Promise.all([
    isAdmin ? getEmployees() : [],
    getCorrectionPlans(),
    getForceMajeure(),
    getIncentives(),
    canReport ? apiGet<IncentiveRecommendation[]>("/incentives/recommendations") : null,
    apiGet<PeriodDeadline>(`/force-majeure/deadlines/${currentAcademicYear()}`),
  ]);
  return (
    <GovernanceView
      isAdmin={isAdmin}
      canReport={canReport}
      people={people.filter((p) => p.is_active).map((p) => ({ id: p.id, full_name: p.full_name }))}
      initial={{ plans, force, incentives, recommended: recommended ?? [], deadline }}
    />
  );
}
