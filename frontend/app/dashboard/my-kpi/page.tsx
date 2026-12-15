import { IconClipboardOff } from "@/components/icons";
import { getTranslations } from "next-intl/server";
import MyKpiView from "@/components/kpi/MyKpiView";
import { Card, EmptyState } from "@/components/ui/kit";
import { getMe } from "@/lib/auth";
import { apiGet } from "@/lib/server";
import type { MyKpi } from "@/lib/types";

export default async function MyKpiPage({ searchParams }: { searchParams: Promise<{ user?: string; category?: string }> }) {
  const [me, { user, category }, t] = await Promise.all([getMe(), searchParams, getTranslations("kpi")]);
  const userId = Number(user) || null;
  const own = !userId || userId === me?.id;
  const data = await apiGet<MyKpi>(`/dashboard/my-kpi${own ? "" : `?user_id=${userId}`}`);
  if (!data) return <Card><EmptyState icon={IconClipboardOff} title={t("unavailable")} /></Card>;
  return <MyKpiView key={data.profile.user_id} initial={data} own={own} openCategory={Number(category) || null} />;
}
