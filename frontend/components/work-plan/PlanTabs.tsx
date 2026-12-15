"use client";

import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import Segmented from "@/components/ui/Segmented";

/** O'zi ham dars beradigan mudir yoki prorektor uchun: o'z rejasi va xodimlariniki. */
export default function PlanTabs({ active, waiting }: { active: "mine" | "team"; waiting: number }) {
  const t = useTranslations("workPlan");
  const router = useRouter();
  return (
    <div className="mb-5 w-fit max-w-full">
      <Segmented label={t("heading")} value={active} onChange={(v) => router.push(v === "mine" ? "/dashboard/work-plan?mine=1" : "/dashboard/work-plan/team")} items={[{ value: "mine", label: t("tabMine") }, { value: "team", label: t("tabTeam"), count: waiting }]} />
    </div>
  );
}
