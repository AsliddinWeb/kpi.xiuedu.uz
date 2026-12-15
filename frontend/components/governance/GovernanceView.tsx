"use client";

import { IconCalendarEvent, IconCheck, IconFileText, IconGift, IconPlus, IconScale, IconUmbrella } from "@/components/icons";
import { useTranslations } from "next-intl";
import { useSearchParams } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { useLiveReload } from "@/components/live/LiveProvider";
import Button from "@/components/ui/Button";
import CommentDialog from "@/components/ui/CommentDialog";
import { Avatar, Card, EmptyState, Notice, PageHeader, Pill } from "@/components/ui/kit";
import type { PersonOption } from "@/components/ui/PersonSelect";
import Segmented from "@/components/ui/Segmented";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/client";
import { fmtDate, fmtScore } from "@/lib/format";
import type { CorrectionPlan, ForceMajeure, Incentive, IncentiveRecommendation, PeriodDeadline } from "@/lib/governance";
import { AcknowledgeDialog, DeadlinesCard, ForceMajeureDialog, IncentiveDialog, PlanDialog, ResolvePlanDialog } from "./dialogs";

type Tab = "forceMajeure" | "plans" | "incentives" | "deadlines";
type Dialog =
  | { kind: "plan" }
  | { kind: "resolvePlan"; plan: CorrectionPlan }
  | { kind: "force" }
  | { kind: "acknowledge" | "closeForce"; item: ForceMajeure }
  | { kind: "incentive"; person?: IncentiveRecommendation }
  | { kind: "revoke"; item: Incentive };

const STAGE_TONE = { individual_plan: "accent", load_reduction: "warning", warning: "warning", termination: "danger" } as const;
const TABS: readonly Tab[] = ["forceMajeure", "plans", "incentives", "deadlines"];
const FORCE_TONE = { pending: "warning", acknowledged: "accent", resolved: "neutral", rejected: "danger" } as const;

/** Nizom 3.3 (choralar zinasi), 3.4/4.3 (rag'bat) va 5 (fors-major) bandlari hamda o'quv yili muddatlari. */
export default function GovernanceView({
  isAdmin,
  canReport,
  people,
  initial,
}: {
  isAdmin: boolean;
  canReport: boolean;
  people: PersonOption[];
  initial: { plans: CorrectionPlan[]; force: ForceMajeure[]; incentives: Incentive[]; recommended: IncentiveRecommendation[]; deadline: PeriodDeadline | null };
}) {
  const t = useTranslations("governance");
  const toast = useToast();
  const [data, setData] = useState(initial);
  // Bildirishnoma kerakli bo'limni ochib beradi (?tab=plans).
  const asked = useSearchParams().get("tab") as Tab | null;
  const [tab, setTab] = useState<Tab>(asked && TABS.includes(asked) ? asked : "forceMajeure");
  useEffect(() => {
    if (asked && TABS.includes(asked)) setTab(asked);
  }, [asked]);
  const [dialog, setDialog] = useState<Dialog | null>(null);

  async function reload() {
    try {
      const [plans, force, incentives, recommended] = await Promise.all([
        api<CorrectionPlan[]>("/correction-plans"),
        api<ForceMajeure[]>("/force-majeure"),
        api<Incentive[]>("/incentives"),
        canReport ? api<IncentiveRecommendation[]>("/incentives/recommendations") : [],
      ]);
      setData((d) => ({ ...d, plans, force, incentives, recommended }));
    } catch (error) {
      toast.fail(error);
    }
  }
  useLiveReload(() => void reload());

  const done = async (message: string) => {
    await reload();
    toast.ok(message);
    setDialog(null);
  };
  const close = () => setDialog(null);
  const rewarded = new Set(data.incentives.filter((i) => i.status === "active").map((i) => i.user_id));
  const suggestions = data.recommended.filter((r) => !rewarded.has(r.user_id));

  return (
    <div>
      <PageHeader title={t("heading")} hint={t("hint")} />
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <Segmented
          label={t("heading")}
          value={tab}
          onChange={setTab}
          items={[
            { value: "forceMajeure", label: t("tabs.forceMajeure"), count: data.force.filter((f) => f.status === "pending").length },
            { value: "plans", label: t("tabs.correctionPlans"), count: data.plans.filter((p) => p.status === "active").length },
            { value: "incentives", label: t("tabs.incentives"), count: suggestions.length },
            { value: "deadlines", label: t("tabs.deadlines") },
          ]}
        />
        {tab === "forceMajeure" && <Button icon={IconPlus} onClick={() => setDialog({ kind: "force" })}>{t("newForceMajeure")}</Button>}
        {tab === "plans" && isAdmin && <Button icon={IconPlus} onClick={() => setDialog({ kind: "plan" })}>{t("newCorrectionPlan")}</Button>}
        {tab === "incentives" && isAdmin && <Button icon={IconPlus} onClick={() => setDialog({ kind: "incentive" })}>{t("newIncentive")}</Button>}
      </div>

      {tab === "forceMajeure" && (
        <>
          <div className="mb-4"><Notice icon={IconUmbrella}>{t("forceRule")}</Notice></div>
          <List empty={<EmptyState icon={IconUmbrella} title={t("noForceMajeure")} />}>
            {data.force.map((f) => (
              <Row
                key={f.id}
                title={f.affected_user_name ?? t("wholeOrganization")}
                pills={
                  <>
                    <Pill tone={FORCE_TONE[f.status]}>{t(`fmStatusValues.${f.status}`)}</Pill>
                    {f.late_notice && <Pill tone="danger">{t("late")}</Pill>}
                    {f.is_long_term && <Pill tone="warning">{t("longTerm")}</Pill>}
                  </>
                }
                meta={[t(`categoryValues.${f.category}`), f.event_date && `${fmtDate(f.event_date)}${f.expected_end_date ? ` – ${fmtDate(f.expected_end_date)}` : ""}`, t("declaredBy", { name: f.declared_by_name })]}
                body={f.description}
                note={f.decision_comment && `${t("decision")}: ${f.decision_comment}${f.extension_days ? ` (${t("extended", { n: f.extension_days })})` : ""}`}
                actions={
                  <>
                    {f.document_name && <a href={`/api/v1/force-majeure/${f.id}/document`} target="_blank" rel="noopener" className="flex items-center gap-1.5 text-sm font-medium text-accent hover:underline"><IconFileText size={16} />{f.document_name}</a>}
                    {isAdmin && f.status === "pending" && <Button size="sm" onClick={() => setDialog({ kind: "acknowledge", item: f })}>{t("acknowledge")}</Button>}
                    {isAdmin && (f.status === "pending" || f.status === "acknowledged") && <Button size="sm" tone="outline" onClick={() => setDialog({ kind: "closeForce", item: f })}>{t(f.status === "pending" ? "reject" : "resolve")}</Button>}
                  </>
                }
              />
            ))}
          </List>
        </>
      )}

      {tab === "plans" && (
        <>
          <div className="mb-4"><Notice icon={IconScale}>{t("planRule")}</Notice></div>
          <List empty={<EmptyState icon={IconScale} title={t("noCorrectionPlans")} />}>
            {data.plans.map((p) => (
              <Row
                key={p.id}
                title={p.user_full_name}
                pills={
                  <>
                    <Pill tone={STAGE_TONE[p.stage]}>{t(`stageValues.${p.stage}`)}</Pill>
                    <Pill tone={p.status === "active" ? "warning" : p.min_score_met ? "success" : "danger"}>{t(p.status === "active" ? "statusValues.active" : p.min_score_met ? "met" : "notMet")}</Pill>
                    {p.positive_dynamics && <Pill tone="success">{t("positive")}</Pill>}
                  </>
                }
                meta={[p.period, t("startedAt", { date: fmtDate(p.started_at) }), p.deadline_at && t("until", { date: fmtDate(p.deadline_at) }), p.load_reduction_percent != null && t("loadTo", { n: fmtScore(p.load_reduction_percent) })]}
                body={p.reason}
                note={p.resolution_comment && `${t("decision")}: ${p.resolution_comment}`}
                actions={isAdmin && p.status === "active" && <Button size="sm" onClick={() => setDialog({ kind: "resolvePlan", plan: p })}>{t("resolve")}</Button>}
              />
            ))}
          </List>
        </>
      )}

      {tab === "incentives" && (
        <>
          <div className="mb-4"><Notice icon={IconGift}>{t("incentiveRule")}</Notice></div>
          {canReport && suggestions.length === 0 && <p className="mb-4 text-sm text-text-2">{t("suggestNone")}</p>}
          {suggestions.length > 0 && (
            <Card className="mb-4">
              <h2 className="border-b border-border px-5 py-3.5 text-base font-bold tracking-tight text-text-1">{t("suggested")}</h2>
              <ul className="divide-y divide-border">
                {suggestions.map((r) => (
                  <li key={r.user_id} className="flex flex-wrap items-center gap-3 px-5 py-3">
                    <span className="min-w-0 flex-1 basis-48"><b className="block text-sm text-text-1">{r.full_name}</b><span className="text-xs text-text-2">{r.position_title}</span></span>
                    <span className="text-sm tabular-nums text-text-2">{t("suggestScore", { score: fmtScore(r.current_score), min: fmtScore(r.minimal_score) })}</span>
                    {isAdmin && <Button size="sm" tone="outline" icon={IconGift} onClick={() => setDialog({ kind: "incentive", person: r })}>{t("reward")}</Button>}
                  </li>
                ))}
              </ul>
            </Card>
          )}
          <List empty={<EmptyState icon={IconGift} title={t("noIncentives")} />}>
            {data.incentives.map((i) => (
              <Row
                key={i.id}
                title={i.user_full_name}
                pills={<><Pill tone="accent">{t(`typeValues.${i.type}`)}</Pill><Pill tone={i.status === "active" ? "success" : "neutral"}>{t(`incentiveStatusValues.${i.status}`)}</Pill></>}
                meta={[i.period, fmtDate(i.decided_at), i.amount != null && t("sum", { n: i.amount.toLocaleString("ru-RU") })]}
                body={[i.title, i.description].filter(Boolean).join(". ")}
                note={i.revoked_reason && `${t("decision")}: ${i.revoked_reason}`}
                actions={isAdmin && i.status === "active" && <Button size="sm" tone="danger-ghost" onClick={() => setDialog({ kind: "revoke", item: i })}>{t("revoke")}</Button>}
              />
            ))}
          </List>
        </>
      )}

      {tab === "deadlines" && (data.deadline ? <DeadlinesCard initial={data.deadline} editable={isAdmin} /> : <Card><EmptyState icon={IconCalendarEvent} title={t("noDeadline")} /></Card>)}

      {dialog?.kind === "plan" && <PlanDialog people={people} onClose={close} onDone={() => done(t("saved"))} />}
      {dialog?.kind === "resolvePlan" && <ResolvePlanDialog plan={dialog.plan} onClose={close} onDone={() => done(t("saved"))} />}
      {dialog?.kind === "force" && <ForceMajeureDialog people={isAdmin ? people : []} onClose={close} onDone={() => done(t("declared"))} />}
      {dialog?.kind === "acknowledge" && <AcknowledgeDialog item={dialog.item} onClose={close} onDone={() => done(t("saved"))} />}
      {dialog?.kind === "closeForce" && (
        <CommentDialog
          title={t(dialog.item.status === "pending" ? "rejectForce" : "resolveForce")}
          label={t("comment")}
          submitLabel={t(dialog.item.status === "pending" ? "reject" : "resolve")}
          intro={<><b className="text-text-1">{dialog.item.affected_user_name ?? t("wholeOrganization")}</b><span className="mt-1 block">{dialog.item.description}</span></>}
          tone={dialog.item.status === "pending" ? "danger" : "primary"}
          icon={dialog.item.status === "pending" ? undefined : IconCheck}
          onClose={close}
          onSubmit={async (comment) => {
            await api(`/force-majeure/${dialog.item.id}/resolve`, { method: "PATCH", json: { comment } });
            await reload();
            toast.ok(t(dialog.item.status === "pending" ? "rejectedToast" : "resolvedToast"));
          }}
        />
      )}
      {dialog?.kind === "incentive" && <IncentiveDialog people={people} person={dialog.person} onClose={close} onDone={() => done(t("saved"))} />}
      {dialog?.kind === "revoke" && (
        <CommentDialog
          title={t("revokeTitle", { name: dialog.item.user_full_name })}
          label={t("reason")}
          submitLabel={t("revoke")}
          tone="danger"
          onClose={close}
          onSubmit={async (reason) => {
            await api(`/incentives/${dialog.item.id}/revoke`, { method: "PATCH", json: { revoked_reason: reason } });
            await reload();
            toast.ok(t("revokedToast"));
          }}
        />
      )}
    </div>
  );
}

function List({ children, empty }: { children: ReactNode[]; empty: ReactNode }) {
  return <Card>{children.length ? <ul className="divide-y divide-border">{children}</ul> : empty}</Card>;
}

function Row({ title, pills, meta, body, note, actions }: { title: string; pills: ReactNode; meta: (string | null | false | undefined)[]; body: string; note?: string | null | false; actions?: ReactNode }) {
  return (
    <li className="flex gap-4 px-5 py-5 sm:px-6">
      <Avatar name={title} size={44} />
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <p className="mr-1 text-[15px] font-bold tracking-tight text-text-1">{title}</p>
          {pills}
        </div>
        <p className="mt-1 text-[13px] text-text-2">{meta.filter(Boolean).join(", ")}</p>
        <p className="mt-2 max-w-3xl whitespace-pre-wrap break-words text-sm leading-relaxed text-text-1">{body}</p>
        {note && <p className="mt-2.5 max-w-3xl rounded-sm bg-surface-alt px-3.5 py-2.5 text-sm text-text-2">{note}</p>}
        {actions && <div className="mt-3 flex flex-wrap items-center gap-3 empty:hidden">{actions}</div>}
      </div>
    </li>
  );
}
