import { useTranslations } from "next-intl";
import { useEffect, useRef } from "react";
import { IconCalendarStats, IconCheck, IconPencil, IconScale, IconSignature, IconClipboardCheck, type Icon } from "@/components/icons";
import { fmtDate } from "@/lib/format";
import { lastEvent, reviewOf, type WorkPlan } from "@/lib/workPlans";

type Key = "draft" | "head" | "approve" | "first" | "second" | "report";
type Step = { key: Key; icon: Icon; done: boolean; date?: string; from?: string };

/** 3076-son qoidalar va Nizom 2.2-band bo'yicha rejaning butun yo'li. */
export default function PlanSteps({ plan }: { plan: WorkPlan }) {
  const t = useTranslations("workPlan.step");
  const list = useRef<HTMLOListElement>(null);
  const running = ["approved", "reported", "closed"].includes(plan.status);
  // Tuzatishga qaytgan rejada avvalgi yilgi xulosa va kelishuvlar hali o'tilmagan bosqich bo'lib turadi.
  const first = running ? reviewOf(plan, 1) : undefined;
  const second = running ? reviewOf(plan, 2) : undefined;
  const steps: Step[] = [
    { key: "draft", icon: IconPencil, done: !["draft", "returned"].includes(plan.status), date: lastEvent(plan, "submitted")?.created_at },
    ...(plan.head_name ? [{ key: "head" as const, icon: IconScale, done: running || plan.status === "agreed", date: lastEvent(plan, "agreed")?.created_at }] : []),
    { key: "approve", icon: IconSignature, done: running, date: running ? lastEvent(plan, "approved")?.created_at : undefined },
    { key: "first", icon: IconCalendarStats, done: !!first, date: first?.created_at, from: plan.review_from[0] },
    { key: "second", icon: IconCalendarStats, done: !!second, date: second?.created_at, from: plan.review_from[1] },
    { key: "report", icon: IconClipboardCheck, done: plan.status === "closed", date: lastEvent(plan, "report_accepted")?.created_at, from: plan.report_from },
  ];
  // Hisobot topshirilgach navbat mudirda: 1-semestr xulosasi yozilmagan bo'lsa ham oqim orqaga qaytmaydi.
  const current: Key | null =
    plan.status === "closed" ? null
    : plan.status === "reported" ? (second ? "report" : "second")
    : (steps.find((s) => !s.done)?.key ?? null);

  useEffect(() => {
    const box = list.current;
    const active = box?.querySelector<HTMLElement>("[aria-current]");
    if (box && active) box.scrollLeft = active.offsetLeft - (box.clientWidth - active.offsetWidth) / 2;
  }, [current]);

  return (
    <ol ref={list} className="relative flex overflow-x-auto pb-1 [scrollbar-width:none]">
      {steps.map((step, i) => {
        const active = step.key === current;
        const StepIcon = step.done ? IconCheck : step.icon;
        return (
          <li key={step.key} aria-current={active ? "step" : undefined} className="relative flex min-w-28 flex-1 flex-col items-center px-1 text-center">
            {i > 0 && (
              <span aria-hidden className="absolute right-1/2 top-[21px] h-[3px] w-full rounded-full bg-surface-alt">
                {steps[i - 1].done && <span className="grow-x block h-full rounded-full bg-success" style={{ animationDelay: `${i * 110}ms` }} />}
              </span>
            )}
            <span
              data-active={active}
              className={`relative z-10 flex h-11 w-11 items-center justify-center rounded-[14px] ring-4 ring-surface transition-colors ${
                step.done ? "bg-success text-white dark:text-[#0e0c18]" : active ? "bg-accent text-white shadow-[0_8px_18px_-8px_var(--accent)] dark:text-[#0e0c18]" : "bg-surface-alt text-text-3"
              }`}
            >
              <StepIcon size={step.done ? 19 : 22} />
            </span>
            <span className={`mt-2.5 text-[13px] font-semibold leading-tight ${active || step.done ? "text-text-1" : "text-text-3"}`}>{t(step.key)}</span>
            {step.done ? step.date && <span className="mt-0.5 text-xs text-text-3">{fmtDate(step.date)}</span> : step.from && <span className="mt-0.5 text-xs text-text-3">{t("from", { date: fmtDate(step.from) })}</span>}
          </li>
        );
      })}
    </ol>
  );
}
