"use client";

import { IconArrowLeft, IconArrowNarrowRight, IconCheck, IconCornerUpLeft, IconInbox, IconSearch } from "@/components/icons";
import { useTranslations } from "next-intl";
import { useCallback, useEffect, useRef, useState } from "react";
import ArizaView, { clauseOf } from "@/components/ariza/ArizaView";
import { useBadges, useLiveReload } from "@/components/live/LiveProvider";
import Button from "@/components/ui/Button";
import { Card, EmptyState, Field, IconTile, inputClass, PageHeader, Pill } from "@/components/ui/kit";
import Segmented from "@/components/ui/Segmented";
import TimeAgo from "@/components/ui/TimeAgo";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/client";
import { authorShare, fmtScore, parseScore } from "@/lib/format";
import { useIdParam } from "@/lib/useIdParam";
import { CATEGORY_ICON, categoryColor, tone } from "@/lib/tones";
import type { Ariza, ArizaDetail, ArizaStatus, CategoryCode } from "@/lib/types";

const PAGE = 30;
type Mode = "review" | "score";
/** "closed" - xulosadan o'tgan, lekin bandi maksimal ballga yetgan hujjatlar. */
type Tab = ArizaStatus | "closed";
type Queue = { total: number; items: Ariza[] };

/** Mas'ul va Ta'lim sifati bo'limining ish stoli: chapda navbat, o'ngda hujjat va qaror. */
export default function Desk({ mode, categories, initial }: { mode: Mode; categories: CategoryCode[]; initial: Queue }) {
  const t = useTranslations("desk");
  const ta = useTranslations("ariza");
  const tc = useTranslations("category");
  const todo: ArizaStatus = mode === "review" ? "submitted" : "verified";
  const tabs: Tab[] = mode === "review" ? ["submitted", "returned", "verified", "scored"] : ["verified", "closed", "scored"];
  const ts = useTranslations(mode === "review" ? "desk.reviewTabs" : "desk.scoreTabs");

  const [openId, clearOpenId] = useIdParam("ariza");
  const { badges, pull } = useBadges();
  const toast = useToast();
  const [status, setStatus] = useState<Tab>(todo);
  const [category, setCategory] = useState("");
  const [query, setQuery] = useState("");
  const [queue, setQueue] = useState(initial);
  const [loading, setLoading] = useState(false);
  const [selected, setSelected] = useState<number | null>(openId ?? initial.items[0]?.id ?? null);
  const [opened, setOpened] = useState(openId !== null); // telefonda: ro'yxatmi yoki hujjatmi
  const pinned = useRef<number | null>(null); // bildirishnomadan ochilgan hujjat: ro'yxat almashganda joyida qoladi
  const request = useRef(0);
  const filters = useRef("");
  useEffect(() => {
    filters.current = `${status}|${category}|${query}`;
  });

  const load = useCallback(
    async (limit: number): Promise<Queue | null> => {
      const ticket = ++request.current;
      const params = new URLSearchParams({ scope: mode, status: status === "closed" ? "verified" : status, limit: String(limit) });
      if (status === "closed") params.set("closed", "true");
      if (category) params.set("category", category);
      if (query.trim()) params.set("q", query.trim());
      try {
        const next = await api<Queue>(`/arizalar?${params}`);
        if (ticket !== request.current) return null;
        setQueue(next);
        return next;
      } catch (error) {
        if (ticket === request.current) toast.fail(error);
        return null;
      }
    },
    [mode, status, category, query, toast],
  );

  const shown = useRef(load); // ekrandagi ro'yxat qaysi filtr bilan olingan
  useEffect(() => {
    if (shown.current === load) return;
    setLoading(true);
    const timer = setTimeout(async () => {
      const next = await load(PAGE);
      if (!next) return;
      shown.current = load;
      setLoading(false);
      if (pinned.current !== null) {
        pinned.current = null;
        return;
      }
      setSelected(next.items[0]?.id ?? null);
      setOpened(false);
    }, 250);
    return () => clearTimeout(timer);
  }, [load]);

  // Havola yoki bildirishnoma aniq bir hujjatga keltirdi: shu hujjat va u turgan bo'lim ochiladi.
  useEffect(() => {
    if (openId === null) return;
    setSelected(openId);
    setOpened(true);
    let live = true;
    api<ArizaDetail>(`/arizalar/${openId}`)
      .then((ariza) => {
        if (!live) return;
        const tab: Tab = mode === "score" && ariza.status === "verified" && ariza.room === 0 ? "closed" : ariza.status;
        if (tabs.includes(tab)) {
          if (filters.current !== `${tab}||`) pinned.current = openId; // ro'yxat qayta yuklanadi
          setStatus(tab);
          setCategory("");
          setQuery("");
        }
      })
      .catch(() => {});
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- faqat havola o'zgarganda
  }, [openId]);

  const limit = Math.max(PAGE, queue.items.length);
  useLiveReload(() => void load(limit));

  // Qaror qabul qilingach navbatdagi hujjat o'zi ochiladi.
  async function advance(doneId: number) {
    const index = queue.items.findIndex((a) => a.id === doneId);
    const next = await load(limit);
    clearOpenId();
    void pull();
    if (!next) return;
    const rest = next.items.filter((a) => a.id !== doneId);
    setSelected(rest[Math.min(Math.max(index, 0), rest.length - 1)]?.id ?? null);
    if (!rest.length) setOpened(false);
  }

  return (
    <div>
      <div className={opened ? "hidden lg:block" : ""}>
        <PageHeader title={t(`${mode}Title`)} hint={t(`${mode}Hint`)} />
        <div className="mb-4 flex flex-wrap items-center gap-3">
          <Segmented
            label={t("statusFilter")}
            value={status}
            onChange={setStatus}
            items={tabs.map((value) => ({ value, label: ts(value), count: value === todo ? badges[mode] : value === status && !query && !category ? queue.total : undefined }))}
          />
          {categories.length > 1 && (
            <select aria-label={t("category")} value={category} onChange={(e) => setCategory(e.target.value)} className={`${inputClass} !w-auto max-w-full`}>
              <option value="">{t("allCategories")}</option>
              {categories.map((code) => <option key={code} value={code}>{tc(code)}</option>)}
            </select>
          )}
          <label className="relative min-w-52 flex-1 sm:max-w-xs">
            <span className="sr-only">{t("search")}</span>
            <IconSearch size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-text-3" />
            <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder={t("search")} className={`${inputClass} pl-9`} />
          </label>
        </div>
      </div>

      <div className="grid items-start gap-5 lg:grid-cols-[minmax(17rem,22rem)_minmax(0,1fr)]">
        <Card className={`overflow-hidden lg:sticky lg:top-20 lg:block ${opened ? "hidden" : ""}`}>
          {queue.items.length === 0 ? (
            <EmptyState icon={IconInbox} title={t(status === todo && !query ? "emptyTodo" : "empty")} hint={status === todo && !query ? t("emptyTodoHint") : undefined} />
          ) : (
            <ul className={`space-y-0.5 p-2 transition-opacity lg:max-h-[calc(100vh-7rem)] lg:overflow-y-auto ${loading ? "opacity-50" : ""}`}>
              {queue.items.map((a) => (
                <li key={a.id}>
                  <button
                    type="button"
                    aria-current={a.id === selected}
                    onClick={() => {
                      clearOpenId();
                      setSelected(a.id);
                      setOpened(true);
                    }}
                    style={tone(categoryColor(a.category_code))}
                    className={`group flex w-full gap-3 rounded px-3 py-3 text-left outline-none transition-colors duration-200 focus-visible:ring-2 focus-visible:ring-tone ${a.id === selected ? "bg-tone/10" : "hover:bg-surface-alt"}`}
                  >
                    <IconTile icon={CATEGORY_ICON[a.category_code ?? "methodical"]} size={38} />
                    <span className="min-w-0 flex-1">
                    <span className="flex items-baseline justify-between gap-2">
                      <span className="truncate text-sm font-semibold text-text-1">{a.user_full_name}</span>
                      <TimeAgo iso={a.submitted_at} className="shrink-0 text-xs text-text-3" />
                    </span>
                    <span className="mt-0.5 line-clamp-2 text-sm text-text-2">{a.title}</span>
                    <span className="mt-1.5 flex items-center justify-between gap-2 text-xs text-text-3">
                      <span className="truncate"><b className="font-semibold text-text-2">{clauseOf(a.indicator_number, a.sub_item_letter, ta)}</b>{a.category_code && `, ${tc(a.category_code)}`}</span>
                      {a.status === "scored" && <b className="shrink-0 text-success">{ta("points", { score: fmtScore(a.awarded_score) })}</b>}
                      {a.has_pending_act ? <Pill tone="warning">{ta("actShort")}</Pill> : a.status !== "scored" && a.room === 0 && <Pill>{ta("fullShort")}</Pill>}
                    </span>
                    </span>
                  </button>
                </li>
              ))}
              {queue.items.length < queue.total && (
                <li className="p-3 text-center">
                  <Button tone="ghost" size="sm" onClick={() => void load(queue.items.length + PAGE)}>{t("more", { n: queue.total - queue.items.length })}</Button>
                </li>
              )}
            </ul>
          )}
        </Card>

        <Card className={`p-5 lg:block lg:p-6 ${opened ? "" : "hidden"}`}>
          <button type="button" onClick={() => setOpened(false)} className="mb-4 flex items-center gap-1.5 text-sm font-semibold text-text-2 lg:hidden">
            <IconArrowLeft size={17} /> {t("backToQueue")}
          </button>
          {selected === null ? (
            <EmptyState icon={IconInbox} title={t("pickOne")} />
          ) : (
            <ArizaView
              key={selected}
              id={selected}
              mode={mode}
              onChanged={() => void load(limit)}
              action={(ariza) =>
                ariza.status !== todo || ariza.has_pending_act ? null : mode === "review" ? (
                  <ReviewAction ariza={ariza} onDone={() => void advance(ariza.id)} />
                ) : (
                  <ScoreAction ariza={ariza} onDone={() => void advance(ariza.id)} />
                )
              }
            />
          )}
        </Card>
      </div>
    </div>
  );
}

function Phrases({ list, onPick }: { list: string[]; onPick: (text: string) => void }) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {list.map((text) => (
        <button key={text} type="button" onClick={() => onPick(text)} className="min-h-9 rounded-full bg-surface px-3 py-1.5 text-left text-xs font-medium text-text-2 shadow-sm transition-[color,box-shadow] hover:text-accent hover:shadow-soft">
          {text}
        </button>
      ))}
    </div>
  );
}

const append = (current: string, text: string) => (current.trim() ? `${current.trim()} ${text}` : text);

function ReviewAction({ ariza, onDone }: { ariza: ArizaDetail; onDone: () => void }) {
  const t = useTranslations("desk");
  const tu = useTranslations("ui");
  const toast = useToast();
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState<"pass" | "return" | null>(null);
  const ready = comment.trim().length >= 3;

  async function decide(decision: "pass" | "return") {
    setBusy(decision);
    try {
      await api(`/arizalar/${ariza.id}/review`, { method: "POST", json: { decision, comment: comment.trim() } });
      toast.ok(t(decision === "pass" ? "passed" : "returnedToast"));
      onDone();
    } catch (error) {
      toast.fail(error);
      setBusy(null);
    }
  }

  return (
    <section className="space-y-3 rounded bg-accent-soft p-5">
      <Field label={t("conclusion")} hint={tu("minChars", { n: 3 })}>
        <textarea rows={3} maxLength={4000} value={comment} onChange={(e) => setComment(e.target.value)} placeholder={t("conclusionPlaceholder")} className={inputClass} />
      </Field>
      <div className="grid gap-3 sm:grid-cols-[auto_1fr] sm:gap-x-4">
        <span className="text-xs font-semibold text-success sm:pt-2">{t("phrasesPass")}</span>
        <Phrases list={[t("reviewPhrases.p1")]} onPick={(text) => setComment((c) => append(c, text))} />
        <span className="text-xs font-semibold text-danger sm:pt-2">{t("phrasesReturn")}</span>
        <Phrases list={["p2", "p3", "p4"].map((k) => t(`reviewPhrases.${k}`))} onPick={(text) => setComment((c) => append(c, text))} />
      </div>
      <div className="flex flex-wrap gap-2">
        <Button tone="success" icon={IconCheck} busy={busy === "pass"} disabled={!ready || busy !== null} onClick={() => decide("pass")}>{t("pass")}</Button>
        <Button tone="danger" icon={IconCornerUpLeft} busy={busy === "return"} disabled={!ready || busy !== null} onClick={() => decide("return")}>{t("return")}</Button>
      </div>
    </section>
  );
}

function ScoreAction({ ariza, onDone }: { ariza: ArizaDetail; onDone: () => void }) {
  const t = useTranslations("desk");
  const tu = useTranslations("ui");
  const toast = useToast();
  const [score, setScore] = useState("");
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);

  const raw = parseScore(score);
  const invalid = score.trim() !== "" && (raw === null || raw < 0 || raw > ariza.max_score);
  const share = raw === null ? null : authorShare(raw, ariza.authors_count, ariza.split_by_authors, ariza.per_author_cap);
  const awarded = share === null ? null : Math.min(share, ariza.room);
  const ready = raw !== null && !invalid && comment.trim().length >= 3;

  async function submit() {
    setBusy(true);
    try {
      await api(`/arizalar/${ariza.id}/score`, { method: "POST", json: { raw_score: raw, comment: comment.trim() } });
      toast.ok(t("scoredToast", { score: fmtScore(awarded) }));
      onDone();
    } catch (error) {
      toast.fail(error);
      setBusy(false);
    }
  }

  if (ariza.room === 0) return null; // sababini ArizaView aytadi
  return (
    <section className="space-y-3 rounded bg-accent-soft p-5">
      {ariza.reviewer_comment && (
        <p className="text-sm text-text-2"><b className="text-text-1">{t("conclusionBy", { name: ariza.reviewer_name ?? "" })}</b> {ariza.reviewer_comment}</p>
      )}
      <div className="grid gap-3 sm:grid-cols-[14rem_1fr]">
        <Field label={t("rawScore", { max: fmtScore(ariza.max_score) })} error={invalid ? t("scoreRange", { max: fmtScore(ariza.max_score) }) : null}>
          <input inputMode="decimal" value={score} onChange={(e) => setScore(e.target.value)} placeholder="0" className={`${inputClass} text-lg font-bold`} />
        </Field>
        <div className="flex flex-wrap items-center gap-1.5 sm:pt-6">
          {[0.25, 0.5, 0.75, 1].map((k) => {
            const value = fmtScore(ariza.max_score * k);
            return (
              <button key={k} type="button" onClick={() => setScore(value)} className={`h-9 min-w-11 rounded-sm border px-2.5 text-sm font-semibold tabular-nums transition-colors ${score === value ? "border-accent bg-accent text-white dark:text-[#0e0c18]" : "border-border bg-surface text-text-2 hover:border-accent hover:text-accent"}`}>
                {value}
              </button>
            );
          })}
        </div>
      </div>
      {awarded !== null && !invalid && (
        <p className="flex flex-wrap items-center gap-1.5 text-sm text-text-2" aria-live="polite">
          {ariza.split_by_authors && ariza.authors_count > 1 && (
            <>{t("splitPreview", { raw: fmtScore(raw), n: ariza.authors_count, share: fmtScore(share) })}<IconArrowNarrowRight size={16} /></>
          )}
          <b className="text-text-1">{t("willGet", { score: fmtScore(awarded) })}</b>
          {share !== null && share > ariza.room && <span className="text-warning">{t("cappedByRoom", { room: fmtScore(ariza.room) })}</span>}
        </p>
      )}
      <Field label={t("scoreComment")} hint={tu("minChars", { n: 3 })}>
        <textarea rows={2} maxLength={4000} value={comment} onChange={(e) => setComment(e.target.value)} placeholder={t("scoreCommentPlaceholder")} className={inputClass} />
      </Field>
      <Phrases list={["p1", "p2", "p3"].map((k) => t(`scorePhrases.${k}`))} onPick={(text) => setComment((c) => append(c, text))} />
      <Button tone="success" icon={IconCheck} busy={busy} disabled={!ready} onClick={submit}>{t("giveScore")}</Button>
    </section>
  );
}

