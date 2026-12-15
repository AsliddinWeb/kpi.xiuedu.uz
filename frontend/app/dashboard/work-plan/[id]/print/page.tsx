import { getTranslations } from "next-intl/server";
import Link from "next/link";
import { notFound } from "next/navigation";
import PrintButton from "@/components/acts/PrintButton";
import { IconArrowLeft } from "@/components/icons";
import { fmtDate, fmtScore } from "@/lib/format";
import { apiGet } from "@/lib/server";
import { lastEvent, reviewOf, type WorkPlan } from "@/lib/workPlans";

const cell = "border border-text-3/60 px-2 py-1.5 align-top";

/** Shaxsiy ish rejaning chop etiladigan rasmiy ko'rinishi: bo'limlar jadvali, tahlillar va imzolar. */
export default async function PlanPrintPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const [plan, td, t, ta, tr] = await Promise.all([
    /^\d+$/.test(id) ? apiGet<WorkPlan>(`/work-plans/${id}`) : null,
    getTranslations("doc"),
    getTranslations("workPlan"),
    getTranslations("ariza"),
    getTranslations("roles"),
  ]);
  if (!plan) notFound();

  const approved = ["approved", "reported", "closed"].includes(plan.status) ? lastEvent(plan, "approved") : undefined;
  const agreed = plan.status === "agreed" || approved ? lastEvent(plan, "agreed") : undefined;
  const report = plan.status === "reported" || plan.status === "closed" ? lastEvent(plan, "reported") : undefined;
  const facts: [string, string | null][] = [
    [t("doc.name"), plan.user_full_name],
    [t("doc.department"), plan.department],
    [t("doc.position"), plan.employment.length > 0 ? plan.employment.map((e) => [e.position, e.form, e.rate].filter(Boolean).join(", ")).join("; ") : plan.position],
    [t("doc.degree"), [plan.degree, plan.rank].filter(Boolean).join(", ") || null],
  ];

  return (
    <div>
      <div className="no-print mx-auto mb-4 flex max-w-5xl items-center justify-between gap-3">
        <Link href={`/dashboard/work-plan/${plan.id}`} className="flex items-center gap-2 text-sm font-semibold text-text-2 hover:text-text-1"><IconArrowLeft size={16} />{t("doc.back")}</Link>
        <PrintButton label={t("print")} />
      </div>
      <article className="print-landscape mx-auto max-w-5xl rounded-lg bg-surface text-[13px] leading-snug text-text-1 shadow-soft print:max-w-none print:p-0 print:shadow-none max-sm:p-5 sm:p-12">
        <div className="flex flex-wrap justify-between gap-x-8 gap-y-5">
          <p className="max-w-xs font-semibold">{td("org")}</p>
          <div className="w-72">
            <p className="font-bold">{t("doc.approved")}</p>
            <p>{tr(plan.approver_role)}</p>
            <p className="mt-5 border-b border-text-3" />
            <p className="mt-1">{approved ? `${approved.actor_name}, ${fmtDate(approved.created_at)}` : t("doc.date")}</p>
          </div>
        </div>
        <h1 className="mt-10 text-center text-lg font-bold">{t("doc.title", { period: plan.period })}</h1>
        <dl className="mt-6 grid grid-cols-[minmax(7rem,12rem)_1fr] gap-y-1.5">
          {facts.filter(([, v]) => v).map(([label, value]) => <div key={label} className="contents"><dt className="text-text-2">{label}</dt><dd className="font-semibold">{value}</dd></div>)}
        </dl>

        {plan.sections.filter((s) => s.items > 0).map((section, index) => (
          <section key={section.code} className="mt-7">
            <h2 className="mb-2 break-after-avoid text-sm font-bold">{index + 1}. {t(`section.${section.code}`)}</h2>
            <div className="overflow-x-auto print:overflow-visible">
            <table className="w-full min-w-[46rem] border-collapse print:min-w-0">
              <thead>
                <tr className="text-left [&>th]:border [&>th]:border-text-3/60 [&>th]:bg-surface-alt [&>th]:px-2 [&>th]:py-1.5 [&>th]:font-semibold">
                  <th className="w-9">{t("doc.no")}</th><th>{t("doc.work")}</th><th className="w-24">{t("doc.when")}</th><th className="w-28">{t("doc.amount")}</th>
                  {section.code === "teaching" ? <th className="w-16">{t("doc.hours")}</th> : <th className="w-24">{t("doc.clause")}</th>}
                  <th className="w-40">{t("doc.evidence")}</th><th className="w-40">{t("doc.done")}</th>
                </tr>
              </thead>
              <tbody>
                {plan.items.filter((i) => i.section === section.code && i.state === "active").map((i, n) => (
                  <tr key={i.id} className="break-inside-avoid">
                    <td className={cell}>{n + 1}</td>
                    <td className={cell}>{i.title}{i.work_name && i.work_name !== i.title && <span className="block text-text-2">{i.work_name}</span>}</td>
                    <td className={cell}>{t(`semester.${i.semester}`)}{i.due_date && <span className="block">{fmtDate(i.due_date)}</span>}</td>
                    <td className={cell}>{fmtScore(i.quantity)} {i.unit}</td>
                    <td className={cell}>{section.code === "teaching" ? fmtScore(i.hours) : i.kpi && <>{i.kpi.letter ? ta("clauseSub", { number: i.kpi.number, letter: i.kpi.letter }) : ta("clause", { number: i.kpi.number })}{i.planned_score != null && <span className="block">{t("points", { score: fmtScore(i.planned_score) })}</span>}</>}</td>
                    <td className={cell}>{i.evidence}</td>
                    <td className={cell}>{approved && i.done > 0 ? fmtScore(i.done) : ""}{i.done_note && <span className="block">{i.done_note}</span>}</td>
                  </tr>
                ))}
                {section.code === "teaching" && (
                  <tr className="font-bold"><td className={cell} colSpan={4}>{t("doc.total", { first: fmtScore(section.hours_by_semester[1]), second: fmtScore(section.hours_by_semester[2]), year: fmtScore(section.hours_by_semester[0]) })}</td><td className={cell}>{fmtScore(section.hours)}</td><td className={cell} colSpan={2} /></tr>
                )}
              </tbody>
            </table>
            </div>
          </section>
        ))}

        <section className="mt-7 break-inside-avoid">
          <h2 className="mb-2 text-sm font-bold">{t("reviews")}</h2>
          {([1, 2] as const).map((n) => {
            const e = reviewOf(plan, n);
            return <p key={n} className="border-b border-text-3/50 py-2"><b>{t(`semester.${n}`)}:</b> {e ? `${t(`verdict.${e.verdict}`)}. ${e.comment} (${e.actor_name}, ${fmtDate(e.created_at)})` : ""}</p>;
          })}
          <p className="border-b border-text-3/50 py-2"><b>{t("doc.report")}:</b> {report?.comment}</p>
        </section>

        <div className="mt-10 grid break-inside-avoid gap-8 sm:grid-cols-2">
          <Sign label={t("doc.teacher")} name={plan.user_full_name} />
          {(agreed || plan.head_name) && <Sign label={t("doc.head")} name={agreed?.actor_name ?? plan.head_name ?? ""} date={agreed && fmtDate(agreed.created_at)} />}
        </div>
      </article>
    </div>
  );
}

function Sign({ label, name, date }: { label: string; name: string; date?: string }) {
  return (
    <div>
      <p className="text-text-2">{label}</p>
      <p className="mt-7 border-b border-text-3" />
      <p className="mt-1 font-semibold">{name}{date && <span className="font-normal text-text-2">, {date}</span>}</p>
    </div>
  );
}
