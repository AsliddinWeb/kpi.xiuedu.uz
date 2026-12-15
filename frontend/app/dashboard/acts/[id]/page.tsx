import { getTranslations } from "next-intl/server";
import { notFound } from "next/navigation";
import PrintButton from "@/components/acts/PrintButton";
import { ActStatus } from "@/components/acts/act";
import { fmtDate, fmtScore } from "@/lib/format";
import { apiGet } from "@/lib/server";
import type { Act } from "@/lib/types";

/** Aktning chop etiladigan rasmiy ko'rinishi. */
export default async function ActPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const [act, td, t, tc, ts, tst, ta] = await Promise.all([
    /^\d+$/.test(id) ? apiGet<Act>(`/acts/${id}`) : null,
    getTranslations("doc"),
    getTranslations("acts"),
    getTranslations("category"),
    getTranslations("slot"),
    getTranslations("status"),
    getTranslations("ariza"),
  ]);
  if (!act) notFound();

  const s = act.snapshot;
  const score = s.awarded_score == null ? null : fmtScore(Number(s.awarded_score));
  const rows: [string, string | null][] = [
    [t("subject"), [s.user_full_name, s.user_position, s.user_department].filter(Boolean).join(", ")],
    [t("period"), String(s.period)],
    ...(act.kind === "ariza"
      ? ([
          [t("direction"), s.category_code ? tc(String(s.category_code)) : null],
          [t("clause"), [s.sub_item_letter ? ta("clauseSub", { number: String(s.indicator_number), letter: String(s.sub_item_letter) }) : ta("clause", { number: String(s.indicator_number ?? "") }), s.sub_item_label ?? s.indicator_name].filter(Boolean).join(" ")],
          [t("docName"), String(s.title)],
          [t("stateBefore"), tst(String(s.status)) + (score ? `, ${t("points", { score })}` : "")],
          [t("conclusion"), s.reviewer_name ? `${s.reviewer_name}: ${s.reviewer_comment}` : null],
          [t("scoring"), s.scorer_name ? `${s.scorer_name}: ${s.scorer_comment}` : null],
        ] as [string, string | null][])
      : ([[t("recommendation"), `${ts(String(s.slot))}: ${t("points", { score: score ?? "0" })}. ${s.comment ?? ""}`]] as [string, string | null][])),
    [t("reason"), act.reason],
  ];

  return (
    <div className="mx-auto max-w-3xl">
      <div className="no-print mb-4 flex items-center justify-between gap-3">
        <ActStatus status={act.status} />
        <PrintButton label={t("print")} />
      </div>
      <article className="rounded-lg border border-border bg-surface p-8 shadow-sm print:border-0 print:p-0 print:shadow-none sm:p-12">
        <p className="text-center text-sm text-text-2">{td("org")}</p>
        <h1 className="mt-4 text-center text-lg font-bold text-text-1">{t("docTitle", { number: act.number ?? "" })}</h1>
        <p className="mt-1 text-center text-sm text-text-2">{fmtDate(act.requested_at)}</p>
        <dl className="mt-8 divide-y divide-border border-y border-border text-sm">
          {rows.filter(([, value]) => value).map(([label, value]) => (
            <div key={label} className="grid gap-1 py-3 sm:grid-cols-[11rem_1fr] sm:gap-4">
              <dt className="text-text-2">{label}</dt>
              <dd className="whitespace-pre-wrap break-words text-text-1">{value}</dd>
            </div>
          ))}
        </dl>
        <div className="mt-8 space-y-6 text-sm text-text-1">
          <Sign label={t("requestedBy")} name={act.requested_by_name} date={fmtDate(act.requested_at)} />
          {act.decided_by_name && (
            <div>
              <p className="mb-4"><b>{t("decision")}:</b> {t(`status.${act.status}`)}. {act.decision_comment}</p>
              <Sign label={t("decidedBy")} name={act.decided_by_name} date={fmtDate(act.decided_at)} />
            </div>
          )}
        </div>
      </article>
    </div>
  );
}

function Sign({ label, name, date }: { label: string; name: string; date: string }) {
  return (
    <div className="flex flex-wrap items-end gap-x-4 gap-y-2">
      <span className="text-text-2">{label}</span>
      <span className="min-w-32 flex-1 border-b border-text-3" />
      <span className="font-semibold">{name}</span>
      <span className="text-text-2">{date}</span>
    </div>
  );
}
