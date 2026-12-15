"use client";

import { IconCalendarEvent, IconFileDescription, IconSearch, IconStars, IconUsers } from "@/components/icons";
import { useTranslations } from "next-intl";
import { useMemo, useState, type FormEvent } from "react";
import { useBadges, useLiveReload } from "@/components/live/LiveProvider";
import Button from "@/components/ui/Button";
import CommentDialog from "@/components/ui/CommentDialog";
import { Avatar, Card, EmptyState, Field, inputClass, Notice, PageHeader, Pill, Progress } from "@/components/ui/kit";
import Overlay from "@/components/ui/Overlay";
import Segmented from "@/components/ui/Segmented";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/client";
import { fmtDate, fmtScore, parseScore, tashkentToday } from "@/lib/format";
import type { RecommendationRow, RecommendationSheet } from "@/lib/types";
import { plain } from "@/lib/search";

type Filter = "todo" | "done" | "all";

/** Nizom 25-band: har bir rahbar yil yakunida har bir o'qituvchiga o'z balini izoh bilan qo'yadi. */
export default function RecommendationsView({ initial }: { initial: RecommendationSheet }) {
  const t = useTranslations("recommend");
  const ts = useTranslations("slot");
  const tt = useTranslations("track");
  const toast = useToast();
  const { pull } = useBadges();
  const [sheet, setSheet] = useState(initial);
  const [filter, setFilter] = useState<Filter>("todo");
  const [department, setDepartment] = useState("");
  const [query, setQuery] = useState("");
  const [picked, setPicked] = useState<Set<number>>(new Set());
  const [giving, setGiving] = useState<RecommendationRow[] | null>(null);
  const [act, setAct] = useState<RecommendationRow | null>(null);
  useLiveReload(() => {
    api<RecommendationSheet>("/recommendations").then(setSheet).catch(() => {});
  });
  const waits = (r: RecommendationRow) => r.score === null && !r.is_final;

  const done = sheet.rows.filter((r) => !waits(r)).length;
  const departments = useMemo(() => [...new Set(sheet.rows.map((r) => r.department_name).filter((d): d is string => !!d))].sort(), [sheet.rows]);
  const needle = plain(query);
  const rows = sheet.rows.filter(
    (r) =>
      (filter === "all" || (filter === "done") === !waits(r)) &&
      (!department || r.department_name === department) &&
      (!needle || plain(r.full_name).includes(needle)),
  );
  const selectable = sheet.is_open ? rows.filter(waits) : [];
  const allPicked = selectable.length > 0 && selectable.every((r) => picked.has(r.user_id));

  function toggle(id: number) {
    const next = new Set(picked);
    if (!next.delete(id)) next.add(id);
    setPicked(next);
  }

  return (
    <div>
      <PageHeader title={t("title")} hint={t("hint", { slot: ts(sheet.slot), max: fmtScore(sheet.max_score) })} />
      <Card className="mb-5 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm text-text-1">{t("progress", { done, total: sheet.rows.length })}</p>
          <Pill tone={sheet.is_open ? "success" : "warning"} icon={IconCalendarEvent}>
            {t(sheet.is_open ? "openUntil" : "window", { from: fmtDate(sheet.open_from), until: fmtDate(sheet.open_until) })}
          </Pill>
        </div>
        <Progress value={done} max={sheet.rows.length} tone="success" className="mt-3 h-2" />
      </Card>
      {!sheet.is_open && <div className="mb-5"><Notice tone="warning" icon={IconCalendarEvent}>{t(sheet.open_until < tashkentToday() ? "closedPast" : "closedHint", { from: fmtDate(sheet.open_from), until: fmtDate(sheet.open_until) })}</Notice></div>}

      <div className="mb-4 flex flex-wrap items-center gap-3">
        <Segmented
          label={t("filter")}
          value={filter}
          onChange={setFilter}
          items={[
            { value: "todo", label: t("todo"), count: sheet.rows.length - done },
            { value: "done", label: t("done"), count: done },
            { value: "all", label: t("all") },
          ]}
        />
        <select aria-label={t("department")} value={department} onChange={(e) => setDepartment(e.target.value)} className={`${inputClass} !w-auto max-w-full`}>
          <option value="">{t("allDepartments")}</option>
          {departments.map((d) => <option key={d}>{d}</option>)}
        </select>
        <label className="relative min-w-52 flex-1 sm:max-w-xs">
          <span className="sr-only">{t("search")}</span>
          <IconSearch size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-text-3" />
          <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder={t("search")} className={`${inputClass} pl-9`} />
        </label>
      </div>

      <Card className="overflow-hidden">
        {rows.length === 0 ? (
          <EmptyState icon={IconUsers} title={t(filter === "todo" && !needle && !department ? "allDone" : "empty")} />
        ) : (
          <>
            {selectable.length > 0 && (
              <label className="flex items-center gap-3 border-b border-border bg-surface-alt/60 px-5 py-3 text-sm font-medium text-text-2">
                <input
                  type="checkbox"
                  className="h-4 w-4 accent-[var(--accent)]"
                  checked={allPicked}
                  onChange={() => {
                    // Boshqa kafedra yoki qidiruvda oldin tanlanganlar ham saqlanadi.
                    const next = new Set(picked);
                    for (const r of selectable) if (allPicked) next.delete(r.user_id); else next.add(r.user_id);
                    setPicked(next);
                  }}
                />
                {t("selectAll", { n: selectable.length })}
              </label>
            )}
            <ul className="divide-y divide-border">
              {rows.map((r) => (
                <li key={r.user_id} className="flex flex-wrap items-center gap-x-4 gap-y-3 px-5 py-3.5">
                  {sheet.is_open && waits(r) && (
                    <input type="checkbox" aria-label={r.full_name} className="h-4 w-4 accent-[var(--accent)]" checked={picked.has(r.user_id)} onChange={() => toggle(r.user_id)} />
                  )}
                  <Avatar name={r.full_name} src={r.image_url} size={44} />
                  <div className="min-w-0 flex-1 basis-52">
                    <p className="text-[15px] font-semibold text-text-1">{r.full_name}</p>
                    <p className="text-xs text-text-2">{[r.position_title, r.department_name, r.track && tt(r.track)].filter(Boolean).join(", ")}</p>
                    {r.comment && <p className="mt-1 text-xs text-text-2">«{r.comment}»</p>}
                  </div>
                  <p className="text-sm tabular-nums text-text-2">{t("baseScore", { score: fmtScore(r.base_score) })}</p>
                  {r.score === null ? (
                    r.is_final ? <Pill>{t("finalNoScore")}</Pill> : sheet.is_open && <Button size="sm" tone="outline" onClick={() => setGiving([r])}>{t("give")}</Button>
                  ) : (
                    <div className="flex items-center gap-2">
                      <Pill tone="success">{fmtScore(r.score)} / {fmtScore(sheet.max_score)}</Pill>
                      {r.has_pending_act ? (
                        <Pill tone="warning" icon={IconFileDescription}>{t("actPending")}</Pill>
                      ) : (
                        <Button size="sm" tone="ghost" icon={IconFileDescription} onClick={() => setAct(r)}>{t("requestAct")}</Button>
                      )}
                    </div>
                  )}
                </li>
              ))}
            </ul>
          </>
        )}
      </Card>

      {picked.size > 0 && (
        <div className="sticky bottom-20 z-10 mt-4 flex animate-fade-up items-center justify-between gap-3 rounded-lg border border-border bg-surface px-4 py-3 shadow-lg lg:bottom-4">
          <p className="text-sm font-semibold text-text-1">{t("selected", { n: picked.size })}</p>
          <div className="flex gap-2">
            <Button tone="ghost" onClick={() => setPicked(new Set())}>{t("clear")}</Button>
            <Button icon={IconStars} onClick={() => setGiving(sheet.rows.filter((r) => picked.has(r.user_id) && waits(r)))}>{t("give")}</Button>
          </div>
        </div>
      )}

      {giving && (
        <GiveDialog
          rows={giving}
          max={sheet.max_score}
          onClose={() => setGiving(null)}
          onDone={(next) => {
            setSheet(next);
            setPicked(new Set());
            setGiving(null);
            void pull();
          }}
        />
      )}
      {act && (
        <CommentDialog
          title={t("requestAct")}
          intro={t("actHint", { name: act.full_name, score: fmtScore(act.score) })}
          label={t("actReason")}
          submitLabel={t("sendAct")}
          minLength={10}
          onClose={() => setAct(null)}
          onSubmit={async (reason) => {
            await api("/acts", { method: "POST", json: { recommendation_id: act.recommendation_id, reason } });
            setSheet(await api<RecommendationSheet>("/recommendations"));
            toast.ok(t("actSent"));
          }}
        />
      )}
    </div>
  );
}

function GiveDialog({ rows, max, onClose, onDone }: { rows: RecommendationRow[]; max: number; onClose: () => void; onDone: (sheet: RecommendationSheet) => void }) {
  const t = useTranslations("recommend");
  const tu = useTranslations("ui");
  const toast = useToast();
  const [score, setScore] = useState(fmtScore(max));
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);
  const value = parseScore(score);
  const invalid = value === null || value < 0 || value > max;

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    try {
      const sheet = await api<RecommendationSheet>("/recommendations", { method: "POST", json: { user_ids: rows.map((r) => r.user_id), score: value, comment: comment.trim() } });
      toast.ok(t("given", { n: rows.length }));
      onDone(sheet);
    } catch (error) {
      toast.fail(error);
      setBusy(false);
    }
  }

  return (
    <Overlay title={rows.length === 1 ? rows[0].full_name : t("giveMany", { n: rows.length })} variant="dialog" onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        <Field label={t("score", { max: fmtScore(max) })} error={invalid && score ? t("scoreRange", { max: fmtScore(max) }) : null}>
          <input data-autofocus inputMode="decimal" value={score} onChange={(e) => setScore(e.target.value)} className={`${inputClass} text-lg font-bold`} />
        </Field>
        <div className="flex flex-wrap gap-1.5">
          {[0, 0.5, 1, 1.5, 2, 2.5].filter((n) => n <= max).map((n) => (
            <button key={n} type="button" onClick={() => setScore(fmtScore(n))} className={`h-9 min-w-12 rounded-sm border px-3 text-sm font-semibold tabular-nums ${value === n ? "border-accent bg-accent text-white" : "border-border text-text-2 hover:border-accent"}`}>
              {fmtScore(n)}
            </button>
          ))}
        </div>
        <Field label={t("comment")} hint={tu("minChars", { n: 3 })}>
          <textarea rows={3} maxLength={4000} value={comment} onChange={(e) => setComment(e.target.value)} placeholder={t("commentPlaceholder")} className={inputClass} />
        </Field>
        <p className="text-xs text-text-3">{t("finalHint")}</p>
        <div className="flex justify-end gap-2">
          <Button tone="ghost" onClick={onClose}>{tu("cancel")}</Button>
          <Button type="submit" busy={busy} disabled={invalid || comment.trim().length < 3}>{t("save")}</Button>
        </div>
      </form>
    </Overlay>
  );
}
