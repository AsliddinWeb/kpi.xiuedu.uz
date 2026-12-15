import type { Tone } from "@/components/ui/kit";
import { lastEvent, reviewOf, type PlanEvent, type SectionCode, type WorkPlan } from "@/lib/workPlans";

export type Guide = { key: string; tone: Tone; event?: PlanEvent; date?: string };

/** Sahifa tepasidagi bitta qator: reja hozir kimda va shu odamdan nima kutilyapti. */
export function planGuide(plan: WorkPlan, empty: SectionCode[], today: string): Guide {
  const proposals = plan.items.some((i) => i.state === "proposed");
  if (plan.is_owner) {
    switch (plan.status) {
      case "draft":
        return { key: empty.length ? "fill" : "ready", tone: empty.length ? "accent" : "success" };
      case "returned":
        return { key: "returned", tone: "danger", event: lastEvent(plan, "returned") };
      case "submitted":
        return { key: "waitHead", tone: "warning" };
      case "agreed":
        return { key: "waitApprover", tone: "warning" };
      case "reported":
        return { key: "waitReport", tone: "warning" };
      case "closed":
        return { key: "closed", tone: "success" };
      case "approved": {
        const report = lastEvent(plan, "report_returned", "reported");
        if (report?.action === "report_returned") return { key: "reportReturned", tone: "danger", event: report };
        if (proposals) return { key: "waitProposal", tone: "warning" };
        return today < plan.report_from ? { key: "running", tone: "accent", date: plan.report_from } : { key: "reportNow", tone: "accent" };
      }
    }
  }
  if (plan.can_decide) {
    if (plan.status === "reported") return { key: reviewOf(plan, 2) ? "decideReport" : "secondFirst", tone: "accent" };
    return { key: plan.status === "submitted" ? "decideAgree" : "decideApprove", tone: "accent" };
  }
  if (plan.can_review) {
    if (proposals) return { key: "decideProposal", tone: "accent" };
    for (const n of [1, 2] as const) {
      if (!reviewOf(plan, n) && today >= plan.review_from[n - 1]) return { key: n === 1 ? "reviewFirst" : "reviewSecond", tone: "accent" };
    }
    return { key: "headIdle", tone: "neutral", date: plan.review_from[1] };
  }
  return { key: `view.${plan.status}`, tone: "neutral" };
}
