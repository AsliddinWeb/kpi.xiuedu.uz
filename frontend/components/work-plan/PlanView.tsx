"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { useState } from "react";
import { IconArrowLeft, IconCalendarStats, IconCheck, IconInfoCircle, IconCornerUpLeft, IconMessage, IconPlus, IconPrinter, IconRefresh, IconSend } from "@/components/icons";
import { useBadges, useLiveReload } from "@/components/live/LiveProvider";
import Button from "@/components/ui/Button";
import CommentDialog from "@/components/ui/CommentDialog";
import CountUp from "@/components/ui/CountUp";
import { Avatar, Card, IconTile, Notice, Pill, Progress } from "@/components/ui/kit";
import Overlay from "@/components/ui/Overlay";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/client";
import { fmtDate, fmtDateTime, fmtScore, tashkentToday } from "@/lib/format";
import { SECTIONS, tone } from "@/lib/tones";
import { reviewOf, type Catalog, type PlanEvent, type PlanItem, type SectionCode, type Verdict, type WorkPlan } from "@/lib/workPlans";
import { planGuide } from "./guide";
import ItemForm from "./ItemForm";
import PlanRow from "./PlanRow";
import PlanSteps from "./PlanSteps";
import { VERDICT_TONE } from "./status";

type Dialog = "submit" | "approve" | "return" | "reopen" | "report" | null;
const ORDER = ["teaching", "methodical", "research", "mentoring", "development"] as const;

export default function PlanView({ initial, catalog }: { initial: WorkPlan; catalog: Catalog }) {
  const t = useTranslations("workPlan");
  const tr = useTranslations("roles");
  const toast = useToast();
  const [plan, setPlan] = useState(initial);
  const [form, setForm] = useState<{ section: SectionCode; item?: PlanItem } | null>(null);
  const [dialog, setDialog] = useState<Dialog>(null);
  const [review, setReview] = useState<1 | 2 | null>(null);
  const [syncing, setSyncing] = useState(false);

  const { pull } = useBadges();
  /** O'z amalidan keyin menyudagi "kutmoqda" soni ham darhol yangilansin. */
  const apply = (next: WorkPlan) => {
    setPlan(next);
    void pull();
  };

  useLiveReload(() => {
    api<WorkPlan>(`/work-plans/${plan.id}`).then(setPlan).catch(() => {});
  });

  const running = ["approved", "reported", "closed"].includes(plan.status);
  const empty = ORDER.slice(0, 4).filter((code) => !plan.sections.some((s) => s.code === code && s.items > 0));
  const today = tashkentToday();
  const guide = planGuide(plan, empty, today);
  const reportSoon = today < plan.report_from;
  const needsSecond = plan.status === "reported" && !reviewOf(plan, 2);
  const teaching = plan.sections.find((s) => s.code === "teaching")!;
  const post = (path: string, json: unknown) => api<WorkPlan>(`/work-plans/${plan.id}/${path}`, { method: "POST", json }).then(apply);

  async function sync() {
    setSyncing(true);
    try {
      const next = await api<WorkPlan>(`/work-plans/${plan.id}/hemis`, { method: "POST" });
      apply(next);
      const lessons = next.items.filter((i) => i.work_type === "1" && i.done_auto && i.state === "active");
      toast.ok(lessons.length > 0 ? t("synced", { hours: fmtScore(lessons.reduce((sum, i) => sum + i.done, 0)) }) : t("syncedNothing"));
    } catch (error) {
      toast.fail(error);
    }
    setSyncing(false);
  }

  const DIALOGS = {
    submit: { label: t("submitComment"), min: 0, tone: "primary", path: "submit", body: (comment: string) => ({ comment }), done: t("toast.submit") },
    approve: { label: t("comment"), min: 3, tone: "success", path: "decide", body: (comment: string) => ({ approve: true, comment }), done: t(`toast.${plan.status === "submitted" ? "agree" : plan.status === "reported" ? "acceptReport" : "approve"}`) },
    return: { label: t("returnReason"), min: 3, tone: "danger", path: "decide", body: (comment: string) => ({ approve: false, comment }), done: t("toast.return") },
    reopen: { label: t("returnReason"), min: 3, tone: "danger", path: "reopen", body: (comment: string) => ({ comment }), done: t("toast.return") },
    report: { label: t("reportText"), min: 3, tone: "primary", path: "report", body: (comment: string) => ({ comment }), done: t("toast.report") },
  } as const;
  const approveKey = plan.status === "submitted" ? "agree" : plan.status === "reported" ? "acceptReport" : "approve";

  return (
    <div className="space-y-5">
      {!plan.is_owner && <Link href="/dashboard/work-plan/team" className="-mb-2 flex h-10 w-fit items-center gap-2 text-sm font-semibold text-text-2 hover:text-text-1"><IconArrowLeft size={16} />{t("tabTeam")}</Link>}
      <Card className="overflow-hidden">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-4 px-5 pt-5 sm:px-6 sm:pt-6">
          <Avatar name={plan.user_full_name} src={plan.picture_url} size={56} />
          <div className="min-w-0 flex-1 basis-60">
            <p className="text-sm text-text-2">{t("planFor", { period: plan.period })}</p>
            <h1 className="text-xl font-extrabold tracking-[-0.03em] text-text-1 sm:text-2xl">{plan.is_owner ? t("heading") : plan.user_full_name}</h1>
            <p className="mt-0.5 text-sm text-text-2">{[plan.position, plan.department].filter(Boolean).join(", ")}</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link href={`/dashboard/work-plan/${plan.id}/print`} className="group inline-flex h-11 items-center gap-1.5 rounded-sm bg-surface px-4 text-sm font-semibold text-text-1 shadow-sm transition-shadow hover:shadow-soft"><IconPrinter size={19} />{t("print")}</Link>
            {plan.can_edit && <Button icon={IconSend} disabled={empty.length > 0} onClick={() => setDialog("submit")}>{t("submit")}</Button>}
            {plan.can_report && <Button icon={IconSend} disabled={reportSoon || plan.items.some((i) => i.state === "proposed")} title={reportSoon ? t("reportFrom", { date: fmtDate(plan.report_from) }) : undefined} onClick={() => setDialog("report")}>{t("sendReport")}</Button>}
            {plan.can_decide && (
              <>
                <Button tone="danger-ghost" icon={IconCornerUpLeft} onClick={() => setDialog("return")}>{t("return")}</Button>
                <Button tone="success" icon={IconCheck} disabled={needsSecond} onClick={() => setDialog("approve")}>{t(approveKey)}</Button>
              </>
            )}
            {plan.can_reopen && <Button tone="danger-ghost" icon={IconCornerUpLeft} onClick={() => setDialog("reopen")}>{t("reopen")}</Button>}
          </div>
        </div>
        <div className="px-3 pb-6 pt-7"><PlanSteps plan={plan} /></div>
      </Card>

      <Notice tone={guide.tone} icon={guide.tone === "danger" ? IconCornerUpLeft : IconInfoCircle}>
        {guide.event?.comment && <span className="mb-1 block"><b>{guide.event.actor_name}:</b> {guide.event.comment}</span>}
        {t(`guide.${guide.key}`, { list: empty.map((c) => t(`section.${c}`)).join(", "), head: plan.head_name ?? tr(plan.approver_role), approver: tr(plan.approver_role), date: guide.date ? fmtDate(guide.date) : "" })}
        {guide.key === "returned" && empty.length > 0 && ` ${t("guide.fill", { list: empty.map((c) => t(`section.${c}`)).join(", ") })}`}
      </Notice>

      <div className="grid gap-4 lg:grid-cols-3">
        <Summary
          color="var(--c-leadership)"
          label={t("teachingHours")}
          value={teaching.hours}
          suffix={t("hourUnit")}
          bar={[teaching.hours, catalog.recommended_teaching_hours]}
          note={teaching.hours >= catalog.recommended_teaching_hours ? t("hoursEnough", { n: catalog.recommended_teaching_hours }) : t("hoursLess", { n: catalog.recommended_teaching_hours })}
        />
        <Summary
          color="var(--c-science)"
          label={t(running ? "earnedScore" : "expectedScore")}
          value={running ? plan.earned_score : plan.expected_score}
          suffix={running ? t("ofExpected", { n: fmtScore(plan.expected_score) }) : t("ball")}
          bar={running ? [plan.earned_score, plan.expected_score] : [plan.expected_score, plan.minimal_score ?? 90]}
          note={plan.minimal_score == null ? t("scoreNote") : plan.expected_score >= plan.minimal_score ? t("minimalOk", { min: fmtScore(plan.minimal_score) }) : t("minimalShort", { min: fmtScore(plan.minimal_score), left: fmtScore(plan.minimal_score - plan.expected_score) })}
        />
        <Summary
          color="var(--c-international)"
          label={t(running ? "completion" : "itemsPlanned")}
          value={running ? plan.percent : plan.items.filter((i) => i.state === "active").length}
          suffix={running ? "%" : t("itemUnit")}
          bar={running ? [plan.percent, 100] : [4 - empty.length, 4]}
          note={running ? t("completionNote") : t("sectionsFilled", { n: 4 - empty.length })}
        />
      </div>

      {ORDER.map((code) => {
        const section = plan.sections.find((s) => s.code === code)!;
        const items = plan.items.filter((i) => i.section === code);
        const { icon, color } = SECTIONS[code];
        const canAdd = plan.is_owner && (plan.can_edit || plan.status === "approved");
        return (
          <section key={code} id={code} style={tone(color)} className="group/section scroll-mt-20 overflow-hidden rounded-lg bg-surface shadow-soft">
            <header className="group flex flex-wrap items-center gap-x-4 gap-y-3 bg-tone/[0.055] px-5 py-4 sm:px-6">
              <IconTile icon={icon} size={48} />
              <div className="min-w-0 flex-1 basis-52">
                <h2 className="text-lg font-bold tracking-tight text-text-1">{t(`section.${code}`)}</h2>
                <p className="text-[13px] text-text-2">
                  {code === "teaching" && section.items > 0
                    ? t("hoursSplit", { first: fmtScore(section.hours_by_semester[1]), second: fmtScore(section.hours_by_semester[2]), year: fmtScore(section.hours_by_semester[0]) })
                    : t(`sectionHint.${code}`)}
                </p>
              </div>
              {running && section.items > 0 && <span className="text-2xl font-extrabold tracking-tight text-tone"><CountUp value={section.percent} />%</span>}
              {code === "teaching" && plan.is_owner && plan.status !== "closed" && <Button tone="ghost" size="sm" icon={IconRefresh} busy={syncing} onClick={sync}>{t("syncHemis")}</Button>}
              {canAdd && <Button tone="tone" size="sm" icon={IconPlus} onClick={() => setForm({ section: code })}>{t("add")}</Button>}
            </header>
            {items.length === 0 ? (
              <p className="px-6 py-7 text-sm text-text-2">{t(canAdd ? "sectionEmptyOwn" : "sectionEmpty")}</p>
            ) : (
              <ul className="divide-y divide-border">
                {items.map((item) => <PlanRow key={item.id} item={item} plan={plan} onChange={apply} onEdit={() => setForm({ section: code, item })} />)}
              </ul>
            )}
            {code === "teaching" && plan.hemis_hours_at && (
              <div className="space-y-1 border-t border-border px-5 py-3 text-[13px] leading-relaxed text-text-2 sm:px-6">
                <p>{t("hemisAt", { time: fmtDateTime(plan.hemis_hours_at) })}</p>
                {plan.hemis_unmatched.length > 0 && <p className="text-warning">{t("hemisUnmatched", { list: plan.hemis_unmatched.join(", ") })}</p>}
              </div>
            )}
          </section>
        );
      })}

      <div className="grid items-start gap-5 lg:grid-cols-[3fr_2fr]">
        <Card className="p-5 sm:p-6">
          <h2 className="text-base font-bold tracking-tight text-text-1">{t("reviews")}</h2>
          <p className="mt-1 text-sm text-text-2">{t("reviewsHint", { who: plan.head_name ?? tr(plan.approver_role) })}</p>
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            {([1, 2] as const).map((n) => {
              const event = reviewOf(plan, n);
              return (
                <div key={n} className="flex flex-col rounded bg-surface-alt p-4">
                  <p className="flex items-center justify-between gap-2 text-sm font-semibold text-text-1">
                    <span className="flex items-center gap-2"><IconCalendarStats size={19} className="text-accent" />{t(`semester.${n}`)}</span>
                    {event?.verdict && <Pill tone={VERDICT_TONE[event.verdict]}>{t(`verdict.${event.verdict}`)}</Pill>}
                  </p>
                  <p className="mb-3 mt-2 text-sm leading-relaxed text-text-2">{event ? event.comment : today < plan.review_from[n - 1] ? t("reviewFrom", { date: fmtDate(plan.review_from[n - 1]) }) : t("notReviewed")}</p>
                  {event && <p className="mt-auto text-xs text-text-3">{event.actor_name}, {fmtDateTime(event.created_at)}</p>}
                  {plan.can_review && today >= plan.review_from[n - 1] && <Button className="mt-3 self-start" tone="outline" size="sm" icon={IconMessage} onClick={() => setReview(n)}>{t(event ? "reviewAgain" : "reviewNow")}</Button>}
                </div>
              );
            })}
          </div>
        </Card>
        <Card className="p-5 sm:p-6">
          <h2 className="mb-4 text-base font-bold tracking-tight text-text-1">{t("history")}</h2>
          <ol className="relative space-y-4 before:absolute before:bottom-2 before:left-[5px] before:top-2 before:w-px before:bg-border">
            {[...plan.events].reverse().map((e, i) => (
              <li key={`${e.created_at}-${i}`} className="relative pl-6">
                <span className={`absolute left-0 top-[5px] h-[11px] w-[11px] rounded-full ring-4 ring-surface ${/return|reject/.test(e.action) ? "bg-danger" : /agreed|approved|accepted/.test(e.action) ? "bg-success" : "bg-accent"}`} />
                <p className="text-sm font-semibold text-text-1">{t(`event.${e.action}`)}{e.semester && `: ${t(`semester.${e.semester}`)}`}</p>
                <p className="text-xs text-text-3">{e.actor_name}, {fmtDateTime(e.created_at)}</p>
                {e.comment && <p className="mt-1 whitespace-pre-wrap break-words text-sm text-text-2">{e.comment}</p>}
              </li>
            ))}
          </ol>
        </Card>
      </div>

      {form && (
        <Overlay title={t(`section.${form.section}`)} onClose={() => setForm(null)}>
          <ItemForm plan={plan} section={form.section} item={form.item} catalog={catalog} onCancel={() => setForm(null)} onDone={(next) => { apply(next); setForm(null); }} />
        </Overlay>
      )}
      {dialog && (
        <CommentDialog
          title={t(`dialog.${dialog === "approve" ? approveKey : dialog}`)}
          label={DIALOGS[dialog].label}
          minLength={DIALOGS[dialog].min}
          tone={DIALOGS[dialog].tone}
          submitLabel={t(dialog === "approve" ? approveKey : dialog === "report" ? "sendReport" : dialog)}
          onSubmit={async (comment) => { await post(DIALOGS[dialog].path, DIALOGS[dialog].body(comment)); toast.ok(DIALOGS[dialog].done); }}
          onClose={() => setDialog(null)}
        />
      )}
      {review && <ReviewDialog semester={review} previous={reviewOf(plan, review)} onSubmit={(body) => post("review", body).then(() => toast.ok(t("toast.review")))} onClose={() => setReview(null)} />}
    </div>
  );
}

function Summary({ label, value, suffix, bar, note, color }: { label: string; value: number; suffix: string; bar: [number, number]; note: string; color: string }) {
  return (
    <div style={tone(color)} className="rounded-lg bg-surface p-5 shadow-soft">
      <p className="text-sm font-medium text-text-2">{label}</p>
      <p className="mt-2 flex items-baseline gap-1.5">
        <CountUp value={value} className="text-[2rem] font-extrabold leading-none tracking-[-0.04em] text-text-1" />
        <span className="text-sm text-text-2">{suffix}</span>
      </p>
      <Progress value={bar[0]} max={bar[1]} tone="tone" className="mt-4 h-2" />
      <p className="mt-2.5 text-[13px] leading-snug text-text-2">{note}</p>
    </div>
  );
}

function ReviewDialog({ semester, previous, onSubmit, onClose }: { semester: 1 | 2; previous?: PlanEvent; onSubmit: (body: { semester: 1 | 2; verdict: Verdict; comment: string }) => Promise<unknown>; onClose: () => void }) {
  const t = useTranslations("workPlan");
  const [verdict, setVerdict] = useState<Verdict | null>(previous?.verdict ?? null);
  return (
    <CommentDialog
      title={t("reviewTitle", { semester: t(`semester.${semester}`) })}
      label={t("comment")}
      submitLabel={t("reviewSave")}
      initial={previous?.comment ?? ""}
      blocked={verdict === null}
      intro={
        <div role="radiogroup" aria-label={t("verdictLabel")} className="grid grid-cols-3 gap-2">
          {(["done", "partial", "not_done"] as const).map((v) => (
            <button key={v} type="button" role="radio" aria-checked={verdict === v} onClick={() => setVerdict(v)} className={`rounded-sm px-2 py-3 text-[13px] font-semibold outline-none transition-[background-color,color,box-shadow] focus-visible:ring-2 focus-visible:ring-accent ${verdict === v ? "bg-accent text-white dark:text-[#0e0c18]" : "bg-surface-alt text-text-2 hover:text-text-1"}`}>
              {t(`verdict.${v}`)}
            </button>
          ))}
        </div>
      }
      onSubmit={async (comment) => { if (verdict) await onSubmit({ semester, verdict, comment }); }}
      onClose={onClose}
    />
  );
}
