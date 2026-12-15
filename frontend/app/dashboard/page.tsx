import { getTranslations } from "next-intl/server";
import { IconInfoCircle } from "@/components/icons";
import Hero from "@/components/dashboard/Hero";
import MyScoreCard from "@/components/dashboard/MyScoreCard";
import OverviewPanel from "@/components/dashboard/OverviewPanel";
import QueueCard from "@/components/dashboard/QueueCard";
import QuickLinks from "@/components/dashboard/QuickLinks";
import TeamCard from "@/components/dashboard/TeamCard";
import { Notice } from "@/components/ui/kit";
import LiveRefresh from "@/components/live/LiveRefresh";
import { getMe } from "@/lib/auth";
import { getTeamSummary } from "@/lib/dashboard";
import { apiGet } from "@/lib/server";
import type { Ariza, MyKpi, Overview } from "@/lib/types";
import type { WorkPlan } from "@/lib/workPlans";

/** Bosh sahifa rolga emas, vazifalarga qarab yig'iladi: bitta odamda bir nechta bo'lim bo'lishi mumkin. */
export default async function DashboardPage() {
  const [user, tr, th] = await Promise.all([getMe(), getTranslations("roles"), getTranslations("home2")]);
  if (!user) return null;
  const caps = user.capabilities;
  const queue = (mode: "review" | "score", show: boolean) => (show ? apiGet<{ total: number; items: Ariza[] }>(`/arizalar?scope=${mode}&status=${mode === "review" ? "submitted" : "verified"}&limit=5`) : null);
  const [kpi, overview, team, plan, toReview, toScore] = await Promise.all([
    caps.can_teach ? apiGet<MyKpi>("/dashboard/my-kpi") : null,
    caps.can_monitor ? apiGet<Overview>("/dashboard/overview") : null,
    caps.has_team && !caps.can_monitor ? getTeamSummary() : null,
    caps.can_teach ? apiGet<WorkPlan>("/work-plans/mine") : null,
    queue("review", caps.review_categories.length > 0),
    queue("score", caps.can_score),
  ]);
  const returned = kpi?.categories.flatMap((c) => c.indicators.flatMap((i) => i.arizalar)).filter((a) => a.status === "returned").length ?? 0;

  return (
    <div className="space-y-5">
      <Hero viewer={{ role: user.role, caps }} name={user.full_name} subtitle={user.hemis_staff_position_name ?? tr(user.role)} returned={returned} kpi={kpi} overview={overview} />
      {caps.needs_direction && <Notice tone="warning" icon={IconInfoCircle}>{th("needsDirection")}</Notice>}
      {caps.has_duty === false && !caps.needs_direction && <Notice icon={IconInfoCircle}>{th("noDuty")}</Notice>}
      {!!toReview?.items.length && <QueueCard mode="review" {...toReview} />}
      {!!toScore?.items.length && <QueueCard mode="score" {...toScore} />}
      {kpi && <MyScoreCard data={kpi} plan={plan} />}
      {overview && <OverviewPanel data={overview} isAdmin={caps.is_admin} />}
      {team && team.length > 0 && <TeamCard team={team} />}
      {!kpi && !overview && !team?.length && <QuickLinks viewer={{ role: user.role, caps }} />}
      <LiveRefresh />
    </div>
  );
}
