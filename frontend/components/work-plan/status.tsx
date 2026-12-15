import { useTranslations } from "next-intl";
import { Pill, type Tone } from "@/components/ui/kit";
import type { PlanStatus, Verdict } from "@/lib/workPlans";

const STATUS_TONE: Record<PlanStatus, Tone> = {
  draft: "neutral", submitted: "warning", agreed: "warning", approved: "success", returned: "danger", reported: "accent", closed: "success",
};
export const VERDICT_TONE: Record<Verdict, Tone> = { done: "success", partial: "warning", not_done: "danger" };

export default function PlanStatusPill({ status }: { status: PlanStatus | null }) {
  const t = useTranslations("workPlan");
  return <Pill tone={status ? STATUS_TONE[status] : "neutral"}>{t(status ? `status.${status}` : "noPlan")}</Pill>;
}
