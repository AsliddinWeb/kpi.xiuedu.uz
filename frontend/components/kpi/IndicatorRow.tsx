"use client";

import { IconCircleCheck, IconChevronDown, IconCornerUpLeft, IconPaperclip, IconPlus } from "@/components/icons";
import { useTranslations } from "next-intl";
import { useState } from "react";
import StatusPill from "@/components/ariza/status";
import Button from "@/components/ui/Button";
import { Pill, Progress } from "@/components/ui/kit";
import type { ArizaTarget } from "@/components/ariza/ArizaForm";
import { fmtDate, fmtScore } from "@/lib/format";
import type { Ariza, KpiIndicator, KpiSubItem } from "@/lib/types";

export function ArizaList({ items, onOpen }: { items: Ariza[]; onOpen: (id: number) => void }) {
  const t = useTranslations("ariza");
  return (
    <ul className="space-y-1.5">
      {items.map((a) => (
        <li key={a.id}>
          <button type="button" onClick={() => onOpen(a.id)} className="group flex w-full flex-wrap items-center gap-x-3 gap-y-1.5 rounded-sm bg-surface px-3.5 py-3 text-left shadow-sm outline-none transition-shadow duration-300 hover:shadow-soft focus-visible:ring-2 focus-visible:ring-accent">
            <span className="min-w-0 flex-1 basis-48">
              <span className="line-clamp-2 text-sm font-semibold text-text-1">{a.title}</span>
              <span className="flex items-center gap-2 text-xs text-text-3">
                {fmtDate(a.submitted_at)}
                {a.files.length > 0 && <span className="flex items-center gap-0.5"><IconPaperclip size={13} />{a.files.length}</span>}
              </span>
              {a.status === "returned" && a.reviewer_comment && <span className="mt-0.5 line-clamp-2 text-xs text-danger">{a.reviewer_comment}</span>}
            </span>
            {a.status === "scored" && <span className="text-sm font-bold tabular-nums text-success">{t("points", { score: fmtScore(a.awarded_score) })}</span>}
            <StatusPill ariza={a} />
          </button>
        </li>
      ))}
    </ul>
  );
}

function Points({ awarded, max }: { awarded: number; max: number }) {
  return (
    <span className="shrink-0 whitespace-nowrap text-sm tabular-nums text-text-2">
      <b className={awarded > 0 ? "text-success" : "text-text-1"}>{fmtScore(awarded)}</b> / {fmtScore(max)}
    </span>
  );
}

/** Nizom bandi: bandchalari (a, b, v ...) ichida ochiladi, hujjat aynan bandchaga yuklanadi.
 *  Tavsiyali bandda (hints) a, b, c ... faqat yo'l-yo'riq: hujjat bandning o'ziga bitta umumiy yuklanadi. */
export default function IndicatorRow({
  indicator,
  categoryRoom,
  canSubmit,
  defaultOpen,
  onAdd,
  onOpen,
}: {
  indicator: KpiIndicator;
  categoryRoom: number;
  canSubmit: boolean;
  defaultOpen: boolean;
  onAdd: (target: ArizaTarget) => void;
  onOpen: (id: number) => void;
}) {
  const t = useTranslations("kpi");
  const ta = useTranslations("ariza");
  const ts = useTranslations("slot");
  const [open, setOpen] = useState(defaultOpen);
  const leader = indicator.sub_items.some((s) => s.leader_slot);
  const closed = !leader && indicator.room === 0;
  const returned = indicator.arizalar.filter((a) => a.status === "returned").length;

  function target(sub: KpiSubItem | null): ArizaTarget {
    return {
      indicatorId: indicator.id,
      subItemId: sub?.id ?? null,
      clause: sub?.letter ? ta("clauseSub", { number: indicator.number ?? "", letter: sub.letter }) : ta("clause", { number: indicator.number ?? "" }),
      text: sub?.label ?? indicator.name,
      maxScore: sub?.max_score ?? indicator.max_score,
      room: Math.min(categoryRoom, sub?.room ?? indicator.room),
      categoryFull: categoryRoom === 0,
      split: indicator.split_by_authors,
      perAuthorCap: sub?.per_author_cap ?? null,
      requiresFile: indicator.requires_file,
      hints: sub ? undefined : indicator.hints,
    };
  }

  return (
    <li className="border-b border-border last:border-0">
      <button type="button" aria-expanded={open} onClick={() => setOpen(!open)} className="flex w-full items-start gap-4 px-5 py-[1.125rem] text-left outline-none transition-colors hover:bg-surface-alt/60 focus-visible:bg-surface-alt sm:px-6">
        <span className={`flex h-9 min-w-9 shrink-0 items-center justify-center rounded-[11px] px-1.5 text-[13px] font-bold ${closed ? "bg-success text-white dark:text-[#0e0c18]" : indicator.awarded > 0 ? "bg-tone text-white dark:text-[#0e0c18]" : "bg-tone/10 text-tone"}`}>
          {closed ? <IconCircleCheck size={16} /> : indicator.number}
        </span>
        <span className="min-w-0 flex-1">
          <span className="block text-[15px] font-medium leading-relaxed text-text-1">{indicator.name}</span>
          <span className="mt-2 flex items-center gap-3">
            <Progress value={indicator.awarded} max={indicator.max_score} tone={closed ? "success" : "tone"} className="h-2 max-w-56 flex-1" />
            {indicator.arizalar.length > 0 && <span className="text-xs text-text-3">{t("docs", { n: indicator.arizalar.length })}</span>}
            {returned > 0 && <Pill tone="danger" icon={IconCornerUpLeft}>{t("toFix", { n: returned })}</Pill>}
          </span>
        </span>
        <Points awarded={indicator.awarded} max={indicator.max_score} />
        <IconChevronDown size={18} className={`mt-0.5 shrink-0 text-text-3 transition-transform duration-200 ${open ? "rotate-180" : ""}`} />
      </button>

      <div className="reveal" data-open={open}>
        <div>
          <div className="space-y-4 px-5 pb-6 pt-1 sm:pl-[4.75rem] sm:pr-6">
            {indicator.split_by_authors && <p className="text-xs text-text-2">{t("splitNote")}</p>}
            {closed && <p className="text-xs font-medium text-success">{t("closedNote")}</p>}
            {indicator.sub_items.length === 0 ? (
              <>
                {indicator.hints.length > 0 && (
                  <div className="rounded bg-surface-alt p-4">
                    <p className="text-xs font-semibold uppercase tracking-wide text-text-3">{t("hintsTitle")}</p>
                    <ul className="mt-2 space-y-1.5">
                      {indicator.hints.map((hint) => {
                        const [, letter, text] = hint.match(/^([a-z])\)\s*(.*)$/i) ?? [null, null, hint];
                        return (
                          <li key={hint} className="flex gap-2 text-sm leading-relaxed text-text-1">
                            {letter && <b className="min-w-4 text-tone">{letter})</b>}
                            <span>{text}</span>
                          </li>
                        );
                      })}
                    </ul>
                    <p className="mt-2.5 text-xs text-text-2">{t("hintsNote", { max: fmtScore(indicator.max_score) })}</p>
                  </div>
                )}
                {indicator.arizalar.length > 0 && <ArizaList items={indicator.arizalar} onOpen={onOpen} />}
                {canSubmit && <Button tone="tone" size="sm" icon={IconPlus} onClick={() => onAdd(target(null))}>{t("addDoc")}</Button>}
              </>
            ) : (
              <ul className="space-y-2.5">
                {indicator.sub_items.map((sub) => {
                  const items = indicator.arizalar.filter((a) => a.sub_item_id === sub.id);
                  return (
                    <li key={sub.id} className="rounded bg-surface-alt p-4">
                      <div className="flex flex-wrap items-start gap-x-3 gap-y-2">
                        <p className="min-w-0 flex-1 basis-56 text-sm leading-relaxed text-text-1">
                          {sub.letter && <b className="mr-1.5 text-tone">{sub.letter})</b>}
                          {sub.label}
                        </p>
                        <Points awarded={sub.awarded} max={sub.max_score} />
                        {canSubmit && !sub.leader_slot && <Button tone="tone" size="sm" icon={IconPlus} onClick={() => onAdd(target(sub))}>{t("addDoc")}</Button>}
                      </div>
                      {!closed && !sub.leader_slot && sub.room === 0 && <p className="mt-1.5 text-xs font-medium text-success">{t("closedNote")}</p>}
                      {sub.leader_slot && (
                        sub.leader_comment ? (
                          <p className="mt-2 rounded-sm bg-surface px-3.5 py-2.5 text-sm text-text-2"><b className="text-text-1">{ts(sub.leader_slot)}:</b> {sub.leader_comment}</p>
                        ) : (
                          <p className="mt-1.5"><Pill>{t("leaderPending")}</Pill></p>
                        )
                      )}
                      {items.length > 0 && <div className="mt-2.5"><ArizaList items={items} onOpen={onOpen} /></div>}
                    </li>
                  );
                })}
              </ul>
            )}
          </div>
        </div>
      </div>
    </li>
  );
}
