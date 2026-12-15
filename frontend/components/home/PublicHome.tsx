import { IconArrowRight, IconAward, IconChecklist, IconFileUpload, IconUserStar } from "@/components/icons";
import { getTranslations } from "next-intl/server";
import Link from "next/link";
import TopRightControls from "@/components/TopRightControls";
import CountUp from "@/components/ui/CountUp";
import { Avatar, EmptyState, IconTile, Progress } from "@/components/ui/kit";
import ScoreRing from "@/components/ui/ScoreRing";
import type { CompanySettings } from "@/lib/company";
import { fmtScore } from "@/lib/format";
import type { PublicLeaderboardRow, PublicStats } from "@/lib/public";
import type { Theme } from "@/lib/theme-config";
import { CATEGORY_ICON, categoryColor, tone } from "@/lib/tones";
import type { CategoryCode, Track } from "@/lib/types";

const STEPS = [
  { key: "upload", icon: IconFileUpload, color: "var(--c-methodical)" },
  { key: "review", icon: IconChecklist, color: "var(--c-science)" },
  { key: "score", icon: IconAward, color: "var(--c-international)" },
  { key: "leaders", icon: IconUserStar, color: "var(--c-leadership)" },
] as const;
/** Nizomdagi «Ilmiy darajali va unvonlilar» jadvalining ulushlari: halqa yoylari shunga mos bo'linadi. */
const SHARES: [CategoryCode, number][] = [["methodical", 36], ["international", 10], ["science", 34], ["social", 20], ["leadership", 10]];

export function BrandMark({ company, name }: { company: CompanySettings | null; name: string }) {
  return (
    <span className="flex min-w-0 items-center gap-3">
      {company?.logo_url ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={company.logo_url} alt="" className="h-11 w-11 shrink-0 rounded-[14px] bg-white object-contain p-1 shadow-sm" />
      ) : (
        <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-[14px] bg-accent text-base font-bold text-white">{name.charAt(0).toUpperCase()}</span>
      )}
      <span className="truncate text-base font-bold tracking-tight">{name}</span>
    </span>
  );
}

export default async function PublicHome({ theme, company, stats, leaderboard, authenticated }: { theme: Theme; company: CompanySettings | null; stats: PublicStats | null; leaderboard: PublicLeaderboardRow[]; authenticated: boolean }) {
  const [t, tt, tc, td] = await Promise.all([getTranslations("home"), getTranslations("track"), getTranslations("category"), getTranslations("doc")]);
  const name = company?.name ?? t("brand");
  const cover = company?.cover_image_url;

  return (
    <div className="min-h-screen bg-bg p-2.5 text-text-1 sm:p-3">
      <section className="ink-panel dark rounded-xl">
        {cover && <div aria-hidden className="absolute inset-0 -z-10 bg-cover bg-center opacity-20" style={{ backgroundImage: `url("${cover}")` }} />}
        <header className="mx-auto flex h-20 max-w-6xl items-center justify-between gap-3 px-5 text-white">
          <BrandMark company={company} name={name} />
          <TopRightControls theme={theme} authenticated={authenticated} className="flex shrink-0 items-center gap-1" />
        </header>
        <div className="page-enter">
          <div className="mx-auto grid max-w-6xl items-center gap-x-10 gap-y-14 px-5 pb-16 pt-8 sm:pb-24 sm:pt-12 lg:grid-cols-[1.15fr_1fr]">
            <div className="min-w-0">
              <p className="text-[15px] font-semibold text-sidebar-accent">{td("org")}</p>
              <h1 className="mt-4 break-words text-[2rem] font-extrabold leading-[1.08] tracking-[-0.045em] text-white sm:text-[3.35rem]">{t("headline")}</h1>
              <p className="mt-6 max-w-xl text-pretty text-lg leading-relaxed text-white/75">{t("subtext")}</p>
              <div className="mt-9 flex flex-wrap items-center gap-x-7 gap-y-4">
                <Link href={authenticated ? "/dashboard" : "/login"} className="group inline-flex h-[3.25rem] items-center gap-2.5 rounded-sm bg-sidebar-accent px-7 text-[15px] font-bold text-[#2b1c05] outline-none transition-transform duration-300 hover:-translate-y-0.5 focus-visible:ring-2 focus-visible:ring-white active:scale-[0.98]">
                  {t(authenticated ? "openDashboard" : "signIn")}
                  <IconArrowRight size={17} className="transition-transform duration-300 group-hover:translate-x-1" />
                </Link>
                <a href="#reyting" className="text-[15px] font-semibold text-white/85 underline-offset-8 hover:text-white hover:underline">{t("seeRanking")}</a>
              </div>
            </div>
            <div className="flex min-w-0 justify-center">
              <ScoreRing size={400} stroke={15} parts={SHARES.map(([code, max]) => ({ key: code, label: tc(code), value: max, max, color: categoryColor(code) }))}>
                <CountUp value={110} className="text-6xl font-extrabold leading-none sm:text-7xl tracking-[-0.05em] text-white" />
                <span className="mt-3 max-w-44 text-sm leading-snug text-white/70">{t("ringLabel")}</span>
              </ScoreRing>
            </div>
          </div>
        </div>
      </section>

      <main className="mx-auto max-w-6xl space-y-24 px-3 py-20 sm:px-5">
        <section className="view-in">
          <h2 className="max-w-2xl text-balance text-3xl font-extrabold tracking-[-0.035em] sm:text-4xl">{t("directionsHeading")}</h2>
          <ul className="mt-8 grid gap-4 sm:grid-cols-6">
            {SHARES.map(([code], i) => (
              <li key={code} style={tone(categoryColor(code))} className={`group lift relative overflow-hidden rounded-lg bg-surface p-6 shadow-soft ${i < 2 ? "sm:col-span-3" : "sm:col-span-2"}`}>
                <IconTile icon={CATEGORY_ICON[code]} size={56} />
                <h3 className="mt-5 text-lg font-bold tracking-tight">{tc(code)}</h3>
                <p className="mt-1.5 max-w-md text-[15px] leading-relaxed text-text-2">{t(`directions.${code}`)}</p>
              </li>
            ))}
          </ul>
        </section>

        <section className="view-in">
          <h2 className="text-3xl font-extrabold tracking-[-0.035em] sm:text-4xl">{t("stepsHeading")}</h2>
          <ol className="relative mt-10 grid gap-x-8 gap-y-10 sm:grid-cols-2 lg:grid-cols-4">
            <span aria-hidden className="absolute left-0 right-0 top-8 hidden h-[3px] rounded-full bg-border lg:block" />
            {STEPS.map(({ key, icon, color }, i) => (
              <li key={key} style={tone(color)} className="group relative">
                <span className="relative inline-block rounded-[21px] bg-bg pr-4"><IconTile icon={icon} size={66} /></span>
                <h3 className="mt-5 text-lg font-bold tracking-tight"><span className="text-tone">{i + 1}.</span> {t(`steps.${key}.title`)}</h3>
                <p className="mt-1.5 text-[15px] leading-relaxed text-text-2">{t(`steps.${key}.body`)}</p>
              </li>
            ))}
          </ol>
        </section>

        {stats && (
          <section className="view-in rounded-xl bg-surface p-7 shadow-soft sm:p-10">
            <h2 className="text-xl font-bold tracking-tight">{t("now", { year: stats.academic_year ?? "" })}</h2>
            <dl className="mt-7 grid grid-cols-2 gap-x-6 gap-y-8 lg:grid-cols-4">
              {([["statsNew", stats.arizalar_new, "var(--accent)"], ["statsReview", stats.arizalar_in_review, "var(--warning)"], ["statsApproved", stats.arizalar_approved, "var(--success)"], ["statsReturned", stats.arizalar_rejected, "var(--danger)"]] as const).map(([key, value, color]) => (
                <div key={key} className="flex flex-col-reverse border-l-[3px] pl-5" style={{ borderColor: color }}>
                  <dt className="mt-2 text-[15px] text-text-2">{t(key)}</dt>
                  <dd className="text-5xl font-extrabold leading-none tracking-[-0.045em]"><CountUp value={value} /></dd>
                </div>
              ))}
            </dl>
          </section>
        )}

        <section id="reyting" className="view-in scroll-mt-6">
          <h2 className="text-3xl font-extrabold tracking-[-0.035em] sm:text-4xl">{t("rankingHeading")}</h2>
          <p className="mb-7 mt-2 text-[15px] text-text-2">{t("rankingHint", { year: stats?.academic_year ?? "" })}</p>
          <div className="grid items-start gap-5 lg:grid-cols-2">
            {(["titled", "untitled"] as const).map((track) => <Ranking key={track} title={tt(track)} empty={t("rankingEmpty")} rows={leaderboard.filter((r) => r.track === (track as Track))} />)}
          </div>
        </section>
      </main>

      <footer className="mx-auto max-w-6xl px-5 pb-8 text-sm text-text-2">© {new Date().getFullYear()} {td("org")}</footer>
    </div>
  );
}

function Ranking({ title, rows, empty }: { title: string; rows: PublicLeaderboardRow[]; empty: string }) {
  return (
    <section className="rounded-lg bg-surface shadow-soft">
      <h3 className="px-6 pb-2 pt-5 text-base font-bold tracking-tight">{title}</h3>
      {rows.length === 0 ? (
        <EmptyState icon={IconAward} title={empty} />
      ) : (
        <ol className="px-3 pb-3">
          {rows.map((row, i) => (
            <li key={`${row.full_name}-${i}`} className="flex items-center gap-3.5 rounded px-3 py-2.5">
              <span className={`w-5 text-center font-extrabold ${i < 3 ? "text-accent" : "text-text-3"}`}>{i + 1}</span>
              <Avatar name={row.full_name} size={40} />
              <span className="min-w-0 flex-1">
                <span className="block text-[15px] font-semibold leading-snug">{row.full_name}</span>
                <span className="block text-[13px] text-text-2">{row.department_name}</span>
              </span>
              <Progress value={row.total_score} max={row.template_max_score} className="hidden h-2 w-24 sm:block" />
              <b className="w-12 text-right text-lg font-extrabold tracking-tight">{fmtScore(row.total_score)}</b>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
