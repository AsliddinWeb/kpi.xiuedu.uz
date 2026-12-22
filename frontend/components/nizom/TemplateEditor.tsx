"use client";

import { IconAlertTriangle, IconPlus, IconTrash } from "@/components/icons";
import { useTranslations } from "next-intl";
import { useState } from "react";
import Button from "@/components/ui/Button";
import { Card, inputClass, Notice, Pill } from "@/components/ui/kit";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/client";
import { fmtScore, parseScore } from "@/lib/format";
import type { Template } from "@/lib/types";

type Sub = { uid: number; id?: number; letter: string; label: string; max: string; cap: string };
type Ind = { uid: number; id?: number; number: string; name: string; max: string; split: boolean; file: boolean; subs: Sub[]; hints: string };
type Cat = { id: number; name: string; bonus: boolean; max: string; indicators: Ind[] };

let uid = 0;
const num = (text: string) => parseScore(text) ?? 0;
const round = (n: number) => Math.round(n * 100) / 100;
const total = (list: { max: string }[]) => round(list.reduce((sum, x) => sum + num(x.max), 0));

function toDraft(template: Template): Cat[] {
  return template.categories.map((c) => ({
    id: c.id, name: c.name, bonus: c.is_bonus_category, max: fmtScore(c.max_score),
    indicators: c.indicators.map((i) => ({
      uid: ++uid, id: i.id, number: i.number ?? "", name: i.name, max: fmtScore(i.max_score), split: i.split_by_authors, file: i.requires_file,
      hints: (i.hints ?? []).join("\n"),
      subs: i.sub_items.map((s) => ({ uid: ++uid, id: s.id, letter: s.letter ?? "", label: s.label, max: fmtScore(s.max_score), cap: s.per_author_cap == null ? "" : fmtScore(s.per_author_cap) })),
    })),
  }));
}

/** Nizomga o'zgartirish kiritilganda matn va ballarni tahrirlash. Yig'indilar yozayotgan paytda tekshiriladi. */
export default function TemplateEditor({ template, onClose, onSaved }: { template: Template; onClose: () => void; onSaved: () => void }) {
  const t = useTranslations("nizom");
  const tu = useTranslations("ui");
  const toast = useToast();
  const [cats, setCats] = useState(() => toDraft(template));
  const [busy, setBusy] = useState(false);

  const patchCat = (id: number, patch: Partial<Cat>) => setCats((list) => list.map((c) => (c.id === id ? { ...c, ...patch } : c)));
  const patchInd = (catId: number, key: number, patch: Partial<Ind>) =>
    setCats((list) => list.map((c) => (c.id === catId ? { ...c, indicators: c.indicators.map((i) => (i.uid === key ? { ...i, ...patch } : i)) } : c)));
  const patchSub = (catId: number, ind: Ind, key: number, patch: Partial<Sub>) => patchInd(catId, ind.uid, { subs: ind.subs.map((s) => (s.uid === key ? { ...s, ...patch } : s)) });

  const base = total(cats.filter((c) => !c.bonus));
  const problems = [
    ...(base !== 100 ? [t("errBase", { sum: fmtScore(base) })] : []),
    ...cats.filter((c) => total(c.indicators) !== num(c.max)).map((c) => t("errCategory", { name: c.name, sum: fmtScore(total(c.indicators)), max: c.max })),
    ...cats.filter((c) => c.bonus).flatMap((c) => c.indicators.filter((i) => i.subs.length && total(i.subs) < num(i.max)).map((i) => t("errIndicator", { number: i.number, sum: fmtScore(total(i.subs)), max: i.max }))),
    ...(cats.some((c) => c.indicators.some((i) => !i.name.trim() || num(i.max) <= 0 || (c.bonus && i.subs.some((s) => !s.label.trim() || num(s.max) <= 0)))) ? [t("errEmpty")] : []),
  ];

  async function save() {
    setBusy(true);
    try {
      await api(`/kpi-templates/${template.id}`, {
        method: "PATCH",
        json: {
          categories: cats.map((c) => ({
            id: c.id, max_score: num(c.max),
            indicators: c.indicators.map((i) => ({
              id: i.id, number: i.number.trim() || null, name: i.name.trim(), max_score: num(i.max), split_by_authors: i.split, requires_file: i.file,
              sub_items: c.bonus ? i.subs.map((s) => ({ id: s.id, letter: s.letter.trim() || null, label: s.label.trim(), max_score: num(s.max), per_author_cap: s.cap.trim() ? num(s.cap) : null })) : [],
              hints: c.bonus ? [] : i.hints.split("\n").map((h) => h.trim()).filter(Boolean),
            })),
          })),
        },
      });
      toast.ok(t("saved"));
      onSaved();
    } catch (error) {
      toast.fail(error);
      setBusy(false);
    }
  }

  return (
    <div className="space-y-5">
      {template.has_arizalar && <Notice tone="warning" icon={IconAlertTriangle}>{t("inUse")}</Notice>}
      {cats.map((c) => (
        <Card key={c.id}>
          <header className="flex flex-wrap items-center gap-3 border-b border-border px-5 py-3.5">
            <h3 className="min-w-0 flex-1 text-sm font-semibold text-text-1">{c.name}</h3>
            <Pill tone={total(c.indicators) === num(c.max) ? "success" : "danger"}>{t("sum", { sum: fmtScore(total(c.indicators)) })}</Pill>
            <input aria-label={t("maxFor", { name: c.name })} inputMode="decimal" value={c.max} onChange={(e) => patchCat(c.id, { max: e.target.value })} className={`${inputClass} !w-20 text-right font-bold`} />
          </header>
          <div className="divide-y divide-border">
            {c.indicators.map((i) => (
              <div key={i.uid} className="space-y-3 px-5 py-4">
                <div className="flex items-start gap-2">
                  <input aria-label={t("number")} value={i.number} maxLength={10} onChange={(e) => patchInd(c.id, i.uid, { number: e.target.value })} className={`${inputClass} !w-14 text-center`} />
                  <textarea aria-label={t("text")} rows={2} value={i.name} onChange={(e) => patchInd(c.id, i.uid, { name: e.target.value })} className={inputClass} />
                  <input aria-label={t("max")} inputMode="decimal" value={i.max} onChange={(e) => patchInd(c.id, i.uid, { max: e.target.value })} className={`${inputClass} !w-20 text-right`} />
                  <button type="button" aria-label={t("remove")} onClick={() => patchCat(c.id, { indicators: c.indicators.filter((x) => x.uid !== i.uid) })} className="rounded-sm p-2.5 text-text-3 hover:bg-danger-soft hover:text-danger"><IconTrash size={16} /></button>
                </div>
                <div className="flex flex-wrap items-center gap-x-5 gap-y-2 sm:pl-16 text-sm text-text-2">
                  <label className="flex items-center gap-2"><input type="checkbox" checked={i.split} onChange={(e) => patchInd(c.id, i.uid, { split: e.target.checked })} className="accent-[var(--accent)]" />{t("splitLabel")}</label>
                  <label className="flex items-center gap-2"><input type="checkbox" checked={i.file} onChange={(e) => patchInd(c.id, i.uid, { file: e.target.checked })} className="accent-[var(--accent)]" />{t("fileLabel")}</label>
                </div>
                {!c.bonus ? (
                  <div className="sm:pl-16">
                    <textarea aria-label={t("hintsLabel")} rows={Math.max(2, i.hints.split("\n").length)} value={i.hints} onChange={(e) => patchInd(c.id, i.uid, { hints: e.target.value })} placeholder={t("hintsPlaceholder")} className={`${inputClass} text-[13px]`} />
                    <p className="mt-1 text-xs text-text-3">{t("hintsHelp")}</p>
                  </div>
                ) : (
                <div className="space-y-2 sm:pl-16">
                  {i.subs.map((s) => (
                    <div key={s.uid} className="flex flex-wrap items-start gap-2 sm:flex-nowrap">
                      <input aria-label={t("letter")} value={s.letter} maxLength={5} onChange={(e) => patchSub(c.id, i, s.uid, { letter: e.target.value })} className={`${inputClass} !w-12 text-center`} />
                      <textarea aria-label={t("text")} rows={1} value={s.label} onChange={(e) => patchSub(c.id, i, s.uid, { label: e.target.value })} className={`${inputClass} min-w-40 flex-1`} />
                      <input aria-label={t("max")} inputMode="decimal" value={s.max} onChange={(e) => patchSub(c.id, i, s.uid, { max: e.target.value })} className={`${inputClass} !w-20 text-right`} />
                      <input aria-label={t("capLabel")} title={t("capLabel")} placeholder={t("capShort")} inputMode="decimal" value={s.cap} onChange={(e) => patchSub(c.id, i, s.uid, { cap: e.target.value })} className={`${inputClass} !w-24 text-right`} />
                      <button type="button" aria-label={t("remove")} onClick={() => patchInd(c.id, i.uid, { subs: i.subs.filter((x) => x.uid !== s.uid) })} className="rounded-sm p-2.5 text-text-3 hover:bg-danger-soft hover:text-danger"><IconTrash size={16} /></button>
                    </div>
                  ))}
                  <Button size="sm" tone="ghost" icon={IconPlus} onClick={() => patchInd(c.id, i.uid, { subs: [...i.subs, { uid: ++uid, letter: "", label: "", max: "", cap: "" }] })}>{t("addSub")}</Button>
                </div>
                )}
              </div>
            ))}
            <div className="px-5 py-3">
              <Button size="sm" tone="ghost" icon={IconPlus} onClick={() => patchCat(c.id, { indicators: [...c.indicators, { uid: ++uid, number: "", name: "", max: "", split: false, file: true, subs: [], hints: "" }] })}>{t("addIndicator")}</Button>
            </div>
          </div>
        </Card>
      ))}
      <div className="sticky bottom-20 z-10 flex flex-wrap items-center gap-3 rounded-lg border border-border bg-surface px-5 py-3.5 shadow-lg lg:bottom-4">
        <div className="min-w-0 flex-1 text-sm">
          {problems.length ? <p className="text-danger">{problems[0]}{problems.length > 1 && ` (+${problems.length - 1})`}</p> : <p className="text-success">{t("balanced")}</p>}
        </div>
        <Button tone="ghost" onClick={onClose}>{tu("cancel")}</Button>
        <Button busy={busy} disabled={problems.length > 0} onClick={save}>{tu("save")}</Button>
      </div>
    </div>
  );
}
