"use client";

import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { IconCalendarEvent, IconCheck, IconClock, IconPaperclip, IconPencil, IconRefresh, IconTarget, IconTrash, IconX } from "@/components/icons";
import Button from "@/components/ui/Button";
import CommentDialog from "@/components/ui/CommentDialog";
import ConfirmDialog from "@/components/ui/ConfirmDialog";
import { Field, inputClass, Pill, Progress } from "@/components/ui/kit";
import Overlay from "@/components/ui/Overlay";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/client";
import { fmtDate, fmtScore, parseScore, tashkentToday } from "@/lib/format";
import { useUnit } from "@/lib/useUnit";
import type { PlanItem, WorkPlan } from "@/lib/workPlans";

type Dialog = "done" | "delete" | "accept" | "reject" | null;

export default function PlanRow({ item, plan, onChange, onEdit }: { item: PlanItem; plan: WorkPlan; onChange: (plan: WorkPlan) => void; onEdit: () => void }) {
  const t = useTranslations("workPlan");
  const ta = useTranslations("ariza");
  const unit = useUnit();
  const toast = useToast();
  const [dialog, setDialog] = useState<Dialog>(null);
  const running = ["approved", "reported", "closed"].includes(plan.status);
  const active = item.state === "active";
  const complete = item.percent >= 100;
  const late = running && active && !complete && item.due_date != null && item.due_date < tashkentToday();
  const canMark = plan.is_owner && plan.status === "approved" && active && !(item.work_type === "1" && item.done_auto);

  return (
    <li className={`group flex gap-4 px-5 py-4 transition-colors hover:bg-surface-alt/70 sm:px-6 ${item.state === "rejected" ? "bg-danger-soft/40" : ""}`}>
      <span className={`mt-0.5 flex h-8 min-w-8 shrink-0 items-center justify-center rounded-[10px] px-1.5 text-xs font-bold ${running && complete && active ? "bg-success text-white dark:text-[#0e0c18]" : "bg-tone/[0.12] text-tone"}`} title={item.number ? t("typeNo", { n: item.number }) : undefined}>
        {running && complete && active ? <IconCheck size={15} /> : (item.number ?? "+")}
      </span>

      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-start gap-x-4 gap-y-1">
          <div className="min-w-0 flex-1 basis-64">
            <p className="text-[15px] font-semibold leading-snug text-text-1">{item.title}</p>
            {item.work_name && item.work_name !== item.title && <p className="mt-0.5 text-[13px] leading-snug text-text-2">{item.work_name}</p>}
          </div>
          <p className="shrink-0 text-right">
            <b className="text-lg font-extrabold tracking-tight text-text-1">{fmtScore(item.hours ?? item.quantity)}</b>
            <span className="ml-1 text-xs text-text-2">{item.hours != null ? t("hourUnit") : unit(item.unit)}</span>
            {item.hours != null && item.unit_hours !== 1 && <span className="block text-xs text-text-3">{fmtScore(item.quantity)} {unit(item.unit)}</span>}
          </p>
        </div>

        <div className="mt-2 flex flex-wrap items-center gap-x-3.5 gap-y-1.5 text-xs text-text-2">
          <span className="font-semibold">{t(`semester.${item.semester}`)}</span>
          {item.due_date && <span className={`flex items-center gap-1 ${late ? "font-semibold text-danger" : ""}`}><IconCalendarEvent size={15} />{fmtDate(item.due_date)}{late && `, ${t("late")}`}</span>}
          {item.kpi && (
            <span className="flex items-center gap-1 font-semibold text-tone" title={item.kpi.label}>
              <IconTarget size={15} />
              {item.kpi.letter ? ta("clauseSub", { number: item.kpi.number, letter: item.kpi.letter }) : ta("clause", { number: item.kpi.number })}
              {item.planned_score != null && `, ${t("points", { score: fmtScore(item.planned_score) })}`}
            </span>
          )}
          {item.evidence && <span className="flex items-center gap-1 text-text-3"><IconPaperclip size={14} />{item.evidence}</span>}
          {item.state === "proposed" && <Pill tone="warning" icon={IconClock}>{t("proposed")}</Pill>}
          {item.state === "rejected" && <Pill tone="danger" icon={IconX}>{t("rejected")}</Pill>}
          {active && item.added_later && <Pill>{t("addedLater")}</Pill>}
        </div>

        {running && active && (
          <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-2">
            <Progress value={item.done} max={item.quantity} tone={complete ? "success" : "tone"} className="h-2 min-w-32 max-w-md flex-1" />
            <span className="text-[13px] text-text-2"><b className="text-text-1">{fmtScore(item.done)}</b> / {fmtScore(item.quantity)}</span>
            {item.done_auto && <span className="flex items-center gap-1 text-xs text-text-3"><IconRefresh size={13} />{t(item.work_type === "1" ? "fromHemis" : "fromDocs")}</span>}
            {canMark && <Button tone="outline" size="sm" icon={IconCheck} onClick={() => setDialog("done")}>{t("markDone")}</Button>}
          </div>
        )}
        {item.done_note && <p className="mt-2 rounded-sm bg-surface-alt px-3 py-2 text-[13px] text-text-2 group-hover:bg-surface">{item.done_note}</p>}

        {item.state === "rejected" && (
          <p className="mt-2 rounded-sm bg-danger-soft px-3 py-2 text-[13px] text-text-1">
            {item.decision_note && <><b>{t("rejectReason")}:</b> {item.decision_note}{" "}</>}
            {plan.is_owner && plan.status === "approved" && <span className="text-text-2">{t("fixAndResend")}</span>}
          </p>
        )}

        {item.state === "proposed" && plan.can_review && (
          <div className="mt-3 flex gap-2">
            <Button size="sm" tone="success" icon={IconCheck} onClick={() => setDialog("accept")}>{t("accept")}</Button>
            <Button size="sm" tone="danger-ghost" icon={IconX} onClick={() => setDialog("reject")}>{t("reject")}</Button>
          </div>
        )}
      </div>

      {(plan.can_edit || (plan.is_owner && plan.status === "approved" && !active)) && (
        <div className="-mr-2 flex shrink-0 flex-col sm:flex-row">
          {(plan.can_edit || item.state === "rejected") && <RowButton label={t("edit")} onClick={onEdit}><IconPencil size={18} /></RowButton>}
          <RowButton label={t("remove")} danger onClick={() => setDialog("delete")}><IconTrash size={18} /></RowButton>
        </div>
      )}

      {dialog === "done" && <DoneDialog item={item} onChange={onChange} onClose={() => setDialog(null)} />}
      {dialog === "delete" && (
        <ConfirmDialog title={t("removeTitle")} text={item.title} label={t("remove")} onConfirm={async () => {
          onChange(await api<WorkPlan>(`/work-plans/items/${item.id}`, { method: "DELETE" }));
          toast.ok(t("toast.itemRemoved"));
        }} onClose={() => setDialog(null)} />
      )}
      {(dialog === "accept" || dialog === "reject") && (
        <CommentDialog
          title={t(dialog === "accept" ? "acceptTitle" : "rejectTitle")}
          intro={item.title}
          label={t("comment")}
          tone={dialog === "accept" ? "success" : "danger"}
          submitLabel={t(dialog)}
          onSubmit={async (comment) => {
            onChange(await api<WorkPlan>(`/work-plans/items/${item.id}/decide`, { method: "POST", json: { approve: dialog === "accept", comment } }));
            toast.ok(t(dialog === "accept" ? "toast.itemAccepted" : "toast.itemRejected"));
          }}
          onClose={() => setDialog(null)}
        />
      )}
    </li>
  );
}

function RowButton({ label, danger, onClick, children }: { label: string; danger?: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button type="button" title={label} aria-label={label} onClick={onClick} className={`flex h-10 w-10 items-center justify-center rounded-full text-text-3 outline-none transition-colors focus-visible:ring-2 focus-visible:ring-accent ${danger ? "hover:bg-danger-soft hover:text-danger" : "hover:bg-accent-soft hover:text-accent"}`}>
      {children}
    </button>
  );
}

function DoneDialog({ item, onChange, onClose }: { item: PlanItem; onChange: (plan: WorkPlan) => void; onClose: () => void }) {
  const t = useTranslations("workPlan");
  const unit = useUnit();
  const tu = useTranslations("ui");
  const toast = useToast();
  const [value, setValue] = useState(fmtScore(Math.max(item.done, item.done_quantity)));
  const [note, setNote] = useState(item.done_note ?? "");
  const [busy, setBusy] = useState(false);
  const amount = parseScore(value);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (amount == null || busy) return;
    setBusy(true);
    try {
      onChange(await api<WorkPlan>(`/work-plans/items/${item.id}/done`, { method: "PATCH", json: { done_quantity: amount, done_note: note } }));
      toast.ok(t("doneToast"));
      onClose();
    } catch (error) {
      toast.fail(error);
      setBusy(false);
    }
  }

  return (
    <Overlay title={t("markDone")} variant="dialog" onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        <p className="text-sm text-text-2">{item.title}</p>
        <Field label={t("doneAmount", { max: fmtScore(item.quantity), unit: unit(item.unit) })} hint={item.kpi ? t("docsHint") : undefined}>
          <input data-autofocus inputMode="decimal" value={value} onChange={(e) => setValue(e.target.value)} className={inputClass} />
        </Field>
        <Field label={t("doneNote")} hint={item.evidence ? t("evidenceIs", { text: item.evidence }) : undefined}>
          <textarea rows={3} maxLength={1000} value={note} onChange={(e) => setNote(e.target.value)} className={inputClass} />
        </Field>
        <div className="flex justify-end gap-2">
          <Button tone="ghost" onClick={onClose}>{tu("cancel")}</Button>
          <Button type="submit" icon={IconCheck} busy={busy} disabled={amount == null}>{tu("save")}</Button>
        </div>
      </form>
    </Overlay>
  );
}
