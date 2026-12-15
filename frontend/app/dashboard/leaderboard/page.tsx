import { IconTrophyOff } from "@/components/icons";
import { getTranslations } from "next-intl/server";
import LeaderboardTable from "@/components/leaderboard/LeaderboardTable";
import LiveRefresh from "@/components/live/LiveRefresh";
import { Card, EmptyState, PageHeader } from "@/components/ui/kit";
import { getMe } from "@/lib/auth";
import { getLeaderboard } from "@/lib/dashboard";
import { apiGet } from "@/lib/server";
import type { TemplateSummary } from "@/lib/types";

export default async function LeaderboardPage({ searchParams }: { searchParams: Promise<{ template?: string }> }) {
  const [me, list, { template }, t] = await Promise.all([getMe(), apiGet<TemplateSummary[]>("/kpi-templates"), searchParams, getTranslations("leaderboard")]);
  const templates = (list ?? []).filter((x) => x.track);
  const selected = templates.find((x) => String(x.id) === template) ?? templates.find((x) => x.id === me?.kpi_template_id) ?? templates.find((x) => x.is_active);
  return (
    <div>
      <LiveRefresh />
      <PageHeader title={t("heading")} hint={t("hint")} />
      {selected ? (
        <LeaderboardTable templates={templates} selected={selected} rows={await getLeaderboard(selected.id, selected.academic_year)} currentUserId={me?.id ?? 0} />
      ) : (
        <Card><EmptyState icon={IconTrophyOff} title={t("noTemplates")} /></Card>
      )}
    </div>
  );
}
