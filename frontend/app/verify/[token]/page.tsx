import { IconAlertTriangle, IconShieldCheck } from "@/components/icons";
import type { Metadata } from "next";
import { getLocale, getTranslations } from "next-intl/server";
import Link from "next/link";
import HashCheck from "@/components/reports/HashCheck";
import { getCompanySettings } from "@/lib/company";
import { fmtDateTime, fmtScore, fmtSize } from "@/lib/format";
import { apiGet } from "@/lib/server";

type Verified = {
  number: string | null;
  status: "pending" | "completed" | "failed";
  title: string;
  period: string;
  organization: string | null;
  created_at: string;
  completed_at: string | null;
  created_by: string | null;
  created_by_role: string | null;
  scope: string[];
  summary: { teachers?: number; average_score?: number; documents?: number; faculties?: number; departments?: number };
  pages: number | null;
  size_bytes: number | null;
  sha256: string | null;
};

export const metadata: Metadata = { robots: { index: false, follow: false } };

export default async function VerifyPage({ params }: { params: Promise<{ token: string }> }) {
  const [{ token }, locale, t] = await Promise.all([params, getLocale(), getTranslations("verify")]);
  const report = /^[A-Za-z0-9_-]{20,64}$/.test(token) ? await apiGet<Verified>(`/public/reports/${token}`) : null;
  const company = await getCompanySettings(locale);
  const valid = report?.status === "completed";

  return (
    <main className="min-h-dvh bg-bg px-4 py-10 sm:py-16">
      <div className="mx-auto max-w-xl">
        <div className="mb-6 flex items-center gap-3">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={company?.logo_url ?? "/icon.svg"} alt="" className="size-11 shrink-0 rounded-[14px] bg-white object-contain p-1 shadow-sm" />
          <div className="min-w-0">
            <p className="truncate text-sm font-bold text-text-1">{report?.organization ?? company?.name}</p>
            <p className="text-xs text-text-3">{t("system")}</p>
          </div>
        </div>

        <section className="overflow-hidden rounded-lg bg-surface shadow-soft">
          <div className={`flex items-start gap-3 px-6 py-5 ${valid ? "bg-success-soft" : "bg-danger-soft"}`}>
            {valid ? <IconShieldCheck size={28} className="shrink-0 text-success" /> : <IconAlertTriangle size={28} className="shrink-0 text-danger" />}
            <div>
              <h1 className="text-lg font-extrabold text-text-1">{valid ? t("valid") : report ? t("notReady") : t("notFound")}</h1>
              <p className="mt-0.5 text-sm text-text-2">{valid ? t("validHint") : report ? t("notReadyHint") : t("notFoundHint")}</p>
            </div>
          </div>

          {report && (
            <div className="px-6 py-5">
              <p className="text-xs font-bold tracking-wide text-accent">{report.number}</p>
              <h2 className="mt-1 text-balance text-xl font-extrabold tracking-[-0.02em] text-text-1">{report.title}</h2>
              <dl className="mt-4 grid grid-cols-[auto_1fr] gap-x-6 gap-y-2 text-sm">
                <dt className="text-text-3">{t("period")}</dt><dd className="font-semibold text-text-1">{report.period}</dd>
                <dt className="text-text-3">{t("created")}</dt><dd className="font-semibold text-text-1">{fmtDateTime(report.created_at)}</dd>
                {report.created_by && (<><dt className="text-text-3">{t("author")}</dt><dd className="font-semibold text-text-1">{report.created_by}{report.created_by_role && <span className="block text-xs font-normal text-text-3">{report.created_by_role}</span>}</dd></>)}
                {report.pages != null && (<><dt className="text-text-3">{t("file")}</dt><dd className="font-semibold text-text-1">{t("pages", { n: report.pages })}{report.size_bytes ? ` · ${fmtSize(report.size_bytes)}` : ""}</dd></>)}
              </dl>
              {report.scope.length > 0 && (
                <div className="mt-4 flex flex-wrap gap-1.5">{report.scope.map((s) => <span key={s} className="rounded-full bg-surface-alt px-2.5 py-1 text-xs font-medium text-text-2">{s}</span>)}</div>
              )}
              {valid && (
                <div className="mt-5 grid grid-cols-3 gap-2 text-center">
                  {([
                    [report.summary.teachers ?? 0, t("teachers")],
                    [fmtScore(report.summary.average_score ?? 0), t("average")],
                    [report.summary.documents ?? 0, t("documents")],
                  ] as const).map(([value, label]) => (
                    <div key={label} className="rounded bg-surface-alt px-2 py-3">
                      <p className="text-lg font-extrabold tabular-nums text-text-1">{value}</p>
                      <p className="text-[11px] text-text-3">{label}</p>
                    </div>
                  ))}
                </div>
              )}
              {valid && report.sha256 && <HashCheck expected={report.sha256} />}
            </div>
          )}
        </section>
        <p className="mt-6 text-center text-xs text-text-3"><Link href="/" className="hover:text-text-1">{t("home")}</Link></p>
      </div>
    </main>
  );
}
