"use client";

import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { IconArrowLeft, IconCheck, IconPencil, IconSearch } from "@/components/icons";
import Button from "@/components/ui/Button";
import { Field, IconTile, inputClass } from "@/components/ui/kit";
import Segmented from "@/components/ui/Segmented";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/client";
import { fmtDate, fmtScore, parseScore, tashkentToday } from "@/lib/format";
import { SECTIONS, tone } from "@/lib/tones";
import { useUnit } from "@/lib/useUnit";
import type { Catalog, KpiTarget, PlanItem, SectionCode, WorkPlan } from "@/lib/workPlans";
import { plain } from "@/lib/search";

const CUSTOM = "custom";

/** Avval qoidalardagi ish turi, keyin hajmi: soat va Nizom bandi ish turiga qarab o'zi chiqadi. */
export default function ItemForm({
  plan,
  section,
  item,
  catalog,
  onDone,
  onCancel,
}: {
  plan: WorkPlan;
  section: SectionCode;
  item?: PlanItem;
  catalog: Catalog;
  onDone: (plan: WorkPlan) => void;
  onCancel: () => void;
}) {
  const t = useTranslations("workPlan");
  const unit = useUnit();
  const tu = useTranslations("ui");
  const ta = useTranslations("ariza");
  const toast = useToast();
  const [type, setType] = useState<string | null>(item?.work_type ?? null);
  const [query, setQuery] = useState("");
  const [title, setTitle] = useState(item?.title ?? "");
  const [semester, setSemester] = useState<"0" | "1" | "2">(String(item?.semester ?? 0) as "0" | "1" | "2");
  const [quantity, setQuantity] = useState(item ? fmtScore(item.quantity) : "1");
  const [due, setDue] = useState(item?.due_date ?? "");
  const [kpiKey, setKpiKey] = useState(item?.kpi?.key ?? "");
  const [score, setScore] = useState(item?.planned_score != null ? fmtScore(item.planned_score) : "");
  const [busy, setBusy] = useState(false);

  const types = catalog.work_types.filter((w) => w.section === section);
  const work = types.find((w) => w.key === type);
  const { icon, color } = SECTIONS[section];
  const teaching = section === "teaching";

  function choose(key: string) {
    const next = types.find((w) => w.key === key);
    setType(key);
    setTitle(key === CUSTOM || key === "1" ? "" : (next?.name ?? ""));
    setKpiKey(next?.kpi.length === 1 ? next.kpi[0] : ""); // bir nechta bandga mos kelsa, qaysi biri ekanini odam tanlaydi
    setScore("");
  }

  if (type === null) {
    const q = plain(query);
    const shown = types.filter((w) => !q || plain(w.name).includes(q));
    return (
      <div className="space-y-4">
        <p className="text-sm text-text-2">{t(teaching ? "chooseTeaching" : "chooseType")}</p>
        <div className="relative">
          <IconSearch size={17} className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-text-3" />
          <input data-autofocus value={query} onChange={(e) => setQuery(e.target.value)} placeholder={t("searchType")} aria-label={t("searchType")} className={`${inputClass} pl-10`} />
        </div>
        <ul className="space-y-2" style={tone(color)}>
          {shown.map((w) => (
            <li key={w.key}>
              <button type="button" onClick={() => choose(w.key)} className="group flex w-full items-start gap-3.5 rounded bg-surface px-4 py-3 text-left shadow-sm outline-none transition-[box-shadow,background-color] duration-200 hover:bg-tone/[0.07] focus-visible:ring-2 focus-visible:ring-tone">
                <span className="mt-0.5 flex h-7 min-w-7 shrink-0 items-center justify-center rounded-[9px] bg-tone/[0.12] px-1 text-xs font-bold text-tone">{w.number}</span>
                <span className="min-w-0 flex-1">
                  <span className="block text-sm font-medium leading-snug text-text-1">{w.name}</span>
                  <span className="mt-0.5 block text-xs text-text-3">{w.hours != null ? t("norm", { hours: fmtScore(w.hours), unit: unit(w.unit) }) : t("evidenceIs", { text: w.evidence })}</span>
                </span>
                {w.kpi.length > 0 && <span className="mt-0.5 shrink-0 rounded-full bg-success-soft px-2 py-0.5 text-[11px] font-bold text-success">KPI</span>}
              </button>
            </li>
          ))}
          {!teaching && (
            <li>
              <button type="button" onClick={() => choose(CUSTOM)} className="group flex w-full items-center gap-3.5 rounded border border-dashed border-border px-4 py-3 text-left text-sm font-medium text-text-2 outline-none transition-colors hover:border-tone hover:text-text-1 focus-visible:ring-2 focus-visible:ring-tone">
                <IconPencil size={19} className="text-tone" />{t("customType")}
              </button>
            </li>
          )}
        </ul>
      </div>
    );
  }

  const suggested = (work?.kpi ?? []).map((key) => catalog.kpi_targets.find((k) => k.key === key)).filter((k) => k != null);
  const others = catalog.kpi_targets.filter((k) => !suggested.includes(k));
  const target = catalog.kpi_targets.find((k) => k.key === kpiKey);
  const amount = parseScore(quantity);
  const planned = score.trim() === "" ? null : parseScore(score);
  const tooMany = work?.max_quantity != null && amount != null && amount > work.max_quantity;
  const today = tashkentToday();
  const lastDay = `${Number(plan.period.slice(5))}-08-31`;
  const badDue = due !== "" && due !== item?.due_date && (due < today || due > lastDay);
  const tooHigh = target != null && planned != null && planned > target.max_score;
  const ready = title.trim().length >= 2 && amount != null && amount > 0 && !tooMany && !tooHigh && !badDue && (score.trim() === "" || planned != null);
  const clause = (k: KpiTarget) => (k.letter ? ta("clauseSub", { number: k.number, letter: k.letter }) : ta("clause", { number: k.number }));

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!ready || busy) return;
    setBusy(true);
    try {
      const json = { section, work_type: type, title: title.trim(), semester: Number(semester), quantity: amount, due_date: due || null, kpi_key: kpiKey || null, planned_score: kpiKey ? planned : null };
      onDone(item ? await api<WorkPlan>(`/work-plans/items/${item.id}`, { method: "PUT", json }) : await api<WorkPlan>(`/work-plans/${plan.id}/items`, { method: "POST", json }));
      toast.ok(t(plan.status === "approved" ? "proposedToast" : item ? "itemSaved" : "itemAdded"));
    } catch (error) {
      toast.fail(error);
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-5">
      <div className="flex items-start gap-3.5 rounded bg-surface-alt p-4">
        <IconTile icon={icon} color={color} />
        <div className="min-w-0 flex-1">
          <p className="text-sm font-semibold leading-snug text-text-1">{work ? work.name : t("customType")}</p>
          {work && <p className="mt-0.5 text-xs text-text-2">{t("evidenceIs", { text: work.evidence })}</p>}
        </div>
        {!item && <Button tone="ghost" size="sm" icon={IconArrowLeft} onClick={() => setType(null)}>{t("otherType")}</Button>}
      </div>

      <Field label={t(type === "1" ? "fieldSubject" : "fieldTitle")} hint={type === "1" ? t("subjectHint") : undefined}>
        <textarea data-autofocus rows={type === "1" ? 1 : 2} maxLength={500} value={title} onChange={(e) => setTitle(e.target.value)} className={inputClass} />
      </Field>

      <div>
        <p className="mb-1.5 text-[13px] font-medium text-text-2">{t("fieldWhen")}</p>
        <div className="w-fit max-w-full">
          <Segmented label={t("fieldWhen")} value={semester} onChange={setSemester} items={(["1", "2", "0"] as const).map((value) => ({ value, label: t(`semester.${value}`) }))} />
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <Field
          label={t("fieldQuantity", { unit: work ? unit(work.unit) : t("pieces") })}
          error={tooMany ? t("tooMany", { max: fmtScore(work!.max_quantity) }) : null}
          hint={work?.hours != null && amount != null ? t("hoursCalc", { n: fmtScore(amount), norm: fmtScore(work.hours), total: fmtScore(amount * work.hours) }) : undefined}
        >
          <input inputMode="decimal" value={quantity} onChange={(e) => setQuantity(e.target.value)} className={inputClass} />
        </Field>
        <Field label={t("fieldDue")} error={badDue ? t("badDue", { date: fmtDate(lastDay) }) : null}>
          <input type="date" min={today} max={lastDay} value={due} onChange={(e) => setDue(e.target.value)} className={inputClass} />
        </Field>
      </div>

      {!teaching && (
        <div className="grid gap-4 rounded bg-surface-alt p-4 sm:grid-cols-[1fr_9rem]">
          <Field label={t("fieldKpi")} hint={target ? target.label : t(suggested.length > 1 ? "kpiChoose" : "kpiHint")}>
            <select value={kpiKey} onChange={(e) => { setKpiKey(e.target.value); setScore(""); }} className={inputClass}>
              <option value="">{t("noKpi")}</option>
              {suggested.length > 0 && <optgroup label={t("suggested")}>{suggested.map((k) => <option key={k.key} value={k.key}>{clause(k)} - {k.label.slice(0, 90)}</option>)}</optgroup>}
              <optgroup label={t("allClauses")}>{others.map((k) => <option key={k.key} value={k.key}>{clause(k)} - {k.label.slice(0, 90)}</option>)}</optgroup>
            </select>
          </Field>
          <Field label={t("fieldScore")} error={tooHigh ? t("scoreMax", { max: fmtScore(target!.max_score) }) : null} hint={target ? t("scoreMax", { max: fmtScore(target.max_score) }) : undefined}>
            <input inputMode="decimal" disabled={!target} value={score} onChange={(e) => setScore(e.target.value)} className={inputClass} />
          </Field>
        </div>
      )}

      <div className="flex justify-end gap-2 pt-1">
        <Button tone="ghost" onClick={onCancel}>{tu("cancel")}</Button>
        <Button type="submit" icon={IconCheck} busy={busy} disabled={!ready}>{t(plan.status === "approved" ? "proposeItem" : item ? "saveItem" : "addItem")}</Button>
      </div>
    </form>
  );
}
