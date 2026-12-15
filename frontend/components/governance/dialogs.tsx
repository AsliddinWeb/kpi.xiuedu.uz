"use client";

import { IconInfoCircle } from "@/components/icons";
import { useTranslations } from "next-intl";
import { useState, type FormEvent, type ReactNode } from "react";
import Button from "@/components/ui/Button";
import { Card, Field, inputClass, Notice } from "@/components/ui/kit";
import Overlay from "@/components/ui/Overlay";
import PersonSelect, { type PersonOption } from "@/components/ui/PersonSelect";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/client";
import { currentAcademicYear, fmtDate, tashkentToday } from "@/lib/format";
import type { CorrectionPlan, ForceMajeure, IncentiveRecommendation, PeriodDeadline } from "@/lib/governance";
import FilePicker from "@/components/ui/FilePicker";

type Common = { onClose: () => void; onDone: () => Promise<void> };

const STAGES = ["individual_plan", "load_reduction", "warning", "termination"] as const;
const CATEGORIES = ["natural_disaster", "war_or_unrest", "government_restriction", "system_outage", "utility_outage", "international_restriction", "health_emergency", "other"] as const;
const TYPES = ["monetary", "title", "certificate", "training_trip", "other"] as const;

function FormDialog({ title, ready, submitLabel, onClose, onDone, save, children }: Common & { title: string; ready: boolean; submitLabel: string; save: () => Promise<unknown>; children: ReactNode }) {
  const tu = useTranslations("ui");
  const toast = useToast();
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    try {
      await save();
      await onDone();
    } catch (error) {
      toast.fail(error);
      setBusy(false);
    }
  }

  return (
    <Overlay title={title} variant="dialog" wide onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        {children}
        <div className="flex justify-end gap-2 pt-1">
          <Button tone="ghost" onClick={onClose}>{tu("cancel")}</Button>
          <Button type="submit" busy={busy} disabled={!ready}>{submitLabel}</Button>
        </div>
      </form>
    </Overlay>
  );
}

export function PlanDialog({ people, ...common }: Common & { people: PersonOption[] }) {
  const t = useTranslations("governance");
  const [name, setName] = useState("");
  const [userId, setUserId] = useState<number | null>(null);
  const [stage, setStage] = useState<(typeof STAGES)[number]>("individual_plan");
  const [months, setMonths] = useState("3");
  const [reason, setReason] = useState("");
  return (
    <FormDialog
      {...common}
      title={t("newCorrectionPlan")}
      submitLabel={t("create")}
      ready={userId !== null && reason.trim().length >= 3}
      save={() => api("/correction-plans", { method: "POST", json: { user_id: userId, period: currentAcademicYear(), stage, reason: reason.trim(), target_months: Number(months) } })}
    >
      <Field label={t("selectEmployee")}><PersonSelect people={people} text={name} onText={setName} onPick={setUserId} /></Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t("stage")}>
          <select value={stage} onChange={(e) => setStage(e.target.value as typeof stage)} className={inputClass}>
            {STAGES.map((s) => <option key={s} value={s}>{t(`stageValues.${s}`)}</option>)}
          </select>
        </Field>
        <Field label={t("months")}>
          <select value={months} onChange={(e) => setMonths(e.target.value)} className={inputClass}>{[3, 4, 5, 6].map((m) => <option key={m}>{m}</option>)}</select>
        </Field>
      </div>
      <p className="text-xs text-text-2">{t(`stageHint.${stage}`)}</p>
      <Field label={t("reason")}><textarea rows={3} value={reason} onChange={(e) => setReason(e.target.value)} className={inputClass} /></Field>
    </FormDialog>
  );
}

export function ResolvePlanDialog({ plan, ...common }: Common & { plan: CorrectionPlan }) {
  const t = useTranslations("governance");
  const [met, setMet] = useState<boolean | null>(null);
  const [comment, setComment] = useState("");
  return (
    <FormDialog
      {...common}
      title={t("resolvePlan", { name: plan.user_full_name })}
      submitLabel={t("resolve")}
      ready={met !== null && comment.trim().length >= 3}
      save={() => api(`/correction-plans/${plan.id}/resolve`, { method: "PATCH", json: { min_score_met: met, comment: comment.trim() } })}
    >
      <fieldset>
        <legend className="mb-2 text-[13px] font-medium text-text-2">{t("metQuestion")}</legend>
        <div className="grid gap-2 sm:grid-cols-2">
          {[true, false].map((value) => (
            <label key={String(value)} className={`flex cursor-pointer items-start gap-2.5 rounded-sm border p-3 text-sm ${met === value ? "border-accent bg-accent-soft" : "border-border"}`}>
              <input type="radio" name="met" checked={met === value} onChange={() => setMet(value)} className="mt-0.5 accent-[var(--accent)]" />
              <span><b className="block text-text-1">{t(value ? "met" : "notMet")}</b><span className="text-xs text-text-2">{t(value ? "metHint" : "notMetHint")}</span></span>
            </label>
          ))}
        </div>
      </fieldset>
      <Field label={t("comment")}><textarea rows={3} value={comment} onChange={(e) => setComment(e.target.value)} className={inputClass} /></Field>
    </FormDialog>
  );
}

export function ForceMajeureDialog({ people, ...common }: Common & { people: PersonOption[] }) {
  const t = useTranslations("governance");
  const [name, setName] = useState("");
  const [userId, setUserId] = useState<number | null>(null);
  const [category, setCategory] = useState<(typeof CATEGORIES)[number]>("health_emergency");
  const [from, setFrom] = useState("");
  const [until, setUntil] = useState("");
  const [description, setDescription] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [createdId, setCreatedId] = useState<number | null>(null);

  async function save() {
    // Hujjat yuklanmay qolsa, qayta bosilganda bildirishnoma ikkinchi marta yaratilmaydi.
    const id =
      createdId ??
      (
        await api<ForceMajeure>("/force-majeure", {
          method: "POST",
          json: { affected_user_id: userId, period: currentAcademicYear(), category, description: description.trim(), event_date: from, expected_end_date: until || null },
        })
      ).id;
    setCreatedId(id);
    if (file) {
      const form = new FormData();
      form.set("file", file);
      await api(`/force-majeure/${id}/document`, { method: "POST", form });
    }
  }

  return (
    <FormDialog {...common} title={t("newForceMajeure")} submitLabel={t("declare")} ready={!!from && from <= tashkentToday() && (!until || until >= from) && description.trim().length >= 10 && (!name || userId !== null)} save={save}>
      {people.length > 0 && <Field label={t("affected")} hint={t("affectedHint")}><PersonSelect people={people} text={name} onText={setName} onPick={setUserId} /></Field>}
      <Field label={t("category")}>
        <select value={category} onChange={(e) => setCategory(e.target.value as typeof category)} className={inputClass}>{CATEGORIES.map((c) => <option key={c} value={c}>{t(`categoryValues.${c}`)}</option>)}</select>
      </Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t("eventDate")} hint={t("eventDateHint")} error={from > tashkentToday() ? t("eventDateFuture") : null}><input type="date" required max={tashkentToday()} value={from} onChange={(e) => setFrom(e.target.value)} className={inputClass} /></Field>
        <Field label={t("endDate")} error={until && from && until < from ? t("endDateBefore") : null}><input type="date" min={from} value={until} onChange={(e) => setUntil(e.target.value)} className={inputClass} /></Field>
      </div>
      <Field label={t("description")} hint={t("descriptionHint")}><textarea rows={3} maxLength={4000} value={description} onChange={(e) => setDescription(e.target.value)} className={inputClass} /></Field>
      <Field label={t("document")} hint={t("documentHint")}><FilePicker label={t("document")} accept=".pdf,.jpg,.jpeg,.png,.docx" file={file} onPick={setFile} /></Field>
    </FormDialog>
  );
}

export function AcknowledgeDialog({ item, ...common }: Common & { item: ForceMajeure }) {
  const t = useTranslations("governance");
  const [days, setDays] = useState("0");
  const [comment, setComment] = useState("");
  return (
    <FormDialog
      {...common}
      title={t("acknowledgeTitle")}
      submitLabel={t("acknowledge")}
      ready={days !== "" && Number(days) >= 0 && Number(days) <= 366 && comment.trim().length >= 3}
      save={() => api(`/force-majeure/${item.id}/acknowledge`, { method: "PATCH", json: { extension_days: Number(days), comment: comment.trim() } })}
    >
      {item.is_long_term && <Notice tone="warning" icon={IconInfoCircle}>{t("longTermHint")}</Notice>}
      <div className="rounded-sm bg-surface-alt px-4 py-3 text-sm"><b className="text-text-1">{item.affected_user_name ?? t("wholeOrganization")}</b><p className="mt-1 text-text-2">{item.description}</p></div>
      <Field label={t("extensionDays")} hint={t("extensionHint")}><input data-autofocus type="number" min={0} max={366} value={days} onChange={(e) => setDays(e.target.value)} className={inputClass} /></Field>
      <Field label={t("comment")}><textarea rows={3} value={comment} onChange={(e) => setComment(e.target.value)} className={inputClass} /></Field>
    </FormDialog>
  );
}

export function IncentiveDialog({ people, person, ...common }: Common & { people: PersonOption[]; person?: IncentiveRecommendation }) {
  const t = useTranslations("governance");
  const [name, setName] = useState(person?.full_name ?? "");
  const [userId, setUserId] = useState<number | null>(person?.user_id ?? null);
  const [type, setType] = useState<(typeof TYPES)[number]>("title");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [amount, setAmount] = useState("");
  return (
    <FormDialog
      {...common}
      title={t("newIncentive")}
      submitLabel={t("create")}
      ready={userId !== null && title.trim().length >= 3 && (type !== "monetary" || Number(amount) > 0)}
      save={() =>
        api("/incentives", {
          method: "POST",
          json: { user_id: userId, period: currentAcademicYear(), type, title: title.trim(), description: description.trim() || null, amount: type === "monetary" ? Number(amount) : null },
        })
      }
    >
      <Field label={t("selectEmployee")}><PersonSelect people={people} text={name} onText={setName} onPick={setUserId} /></Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t("type")}><select value={type} onChange={(e) => setType(e.target.value as typeof type)} className={inputClass}>{TYPES.map((x) => <option key={x} value={x}>{t(`typeValues.${x}`)}</option>)}</select></Field>
        {type === "monetary" && <Field label={t("amount")}><input type="number" min={1} value={amount} onChange={(e) => setAmount(e.target.value)} className={inputClass} /></Field>}
      </div>
      <Field label={t("title")}><input value={title} onChange={(e) => setTitle(e.target.value)} className={inputClass} /></Field>
      <Field label={t("basis")}><textarea rows={2} value={description} onChange={(e) => setDescription(e.target.value)} className={inputClass} /></Field>
    </FormDialog>
  );
}

export function DeadlinesCard({ initial, editable }: { initial: PeriodDeadline; editable: boolean }) {
  const t = useTranslations("governance");
  const tu = useTranslations("ui");
  const toast = useToast();
  const [data, setData] = useState(initial);
  const [deadline, setDeadline] = useState(initial.ariza_deadline ?? "");
  const [from, setFrom] = useState(initial.recommendation_from);
  const [until, setUntil] = useState(initial.recommendation_until);
  const [busy, setBusy] = useState(false);

  async function save(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    try {
      setData(await api<PeriodDeadline>(`/force-majeure/deadlines/${initial.period}`, { method: "PUT", json: { ariza_deadline: deadline, recommendation_from: from || null, recommendation_until: until || null } }));
      toast.ok(t("saved"));
    } catch (error) {
      toast.fail(error);
    }
    setBusy(false);
  }

  if (!editable) {
    return (
      <Card className="p-5">
        <dl className="grid gap-5 sm:grid-cols-2">
          <div><dt className="text-sm text-text-2">{t("arizaDeadline")}</dt><dd className="mt-1 text-lg font-bold text-text-1">{data.effective_deadline ? fmtDate(data.effective_deadline) : t("noLimit")}</dd>{data.extension_days > 0 && <dd className="text-xs text-text-3">{t("extended", { n: data.extension_days })}</dd>}</div>
          <div><dt className="text-sm text-text-2">{t("recommendationWindow")}</dt><dd className="mt-1 text-lg font-bold text-text-1">{fmtDate(data.recommendation_from)} – {fmtDate(data.recommendation_until)}</dd></div>
        </dl>
      </Card>
    );
  }
  return (
    <Card className="max-w-2xl p-5">
      <form onSubmit={save} className="space-y-4">
        <h2 className="text-base font-bold tracking-tight text-text-1">{t("deadlinesFor", { period: data.period })}</h2>
        <Field label={t("arizaDeadline")} hint={t("arizaDeadlineHint")}><input type="date" required value={deadline} onChange={(e) => setDeadline(e.target.value)} className={`${inputClass} max-w-56`} /></Field>
        <div className="grid max-w-md gap-4 sm:grid-cols-2">
          <Field label={t("recommendationFrom")}><input type="date" value={from} onChange={(e) => setFrom(e.target.value)} className={inputClass} /></Field>
          <Field label={t("recommendationUntil")}><input type="date" min={from} value={until} onChange={(e) => setUntil(e.target.value)} className={inputClass} /></Field>
        </div>
        <p className="text-xs text-text-2">{t("recommendationHint")}</p>
        <Button type="submit" busy={busy} disabled={!deadline || (!!from && !!until && until < from)}>{tu("save")}</Button>
      </form>
    </Card>
  );
}
