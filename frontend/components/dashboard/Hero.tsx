"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { IconArrowRight, IconCircleCheck, IconHand } from "@/components/icons";
import { useBadges } from "@/components/live/LiveProvider";
import CountUp from "@/components/ui/CountUp";
import ScoreRing from "@/components/ui/ScoreRing";
import { fmtScore } from "@/lib/format";
import { categoryColor } from "@/lib/tones";
import type { MyKpi, Overview } from "@/lib/types";
import { NAV_ITEMS, type Viewer } from "./nav-items";

/** To'q fonda yo'nalish ranglari yorqinroq turi bilan (qorong'i mavzudagi qiymatlar). */
export default function Hero({
  viewer,
  name,
  subtitle,
  returned,
  kpi,
  overview,
}: {
  viewer: Viewer;
  name: string;
  subtitle: string;
  returned: number;
  kpi: MyKpi | null;
  overview: Overview | null;
}) {
  const t = useTranslations("home2");
  const tc = useTranslations("category");
  const tk = useTranslations("kpi");
  const { badges } = useBadges();
  const queues = NAV_ITEMS.filter((item) => item.badge && item.group !== "main" && item.key !== "myKpi" && item.show(viewer) && (item.key !== "acts" || viewer.caps.is_admin));
  const todo = [
    ...(returned ? [{ key: "returned", href: "/dashboard/my-kpi", count: returned }] : []),
    ...queues.map((item) => ({ key: item.key, href: item.href, count: badges[item.badge!] })).filter((x) => x.count > 0),
  ];
  const docs = overview?.pipeline.map((p) => ({ ...p, total: p.submitted + p.verified + p.scored + p.returned })) ?? [];
  const totalDocs = docs.reduce((n, d) => n + d.total, 0);
  const scoredDocs = docs.reduce((n, d) => n + d.scored, 0);

  return (
    <section className="ink-panel dark rounded-xl shadow-lift">
      <div className="flex flex-col gap-8 p-6 sm:p-8 lg:flex-row lg:items-center lg:justify-between lg:gap-10 lg:p-10">
        <div className="min-w-0 flex-1">
          <p className="flex items-center gap-2 text-[15px] font-medium text-white/75">
            <IconHand size={24} className="wave text-sidebar-accent" />
            {t("hello")}
          </p>
          <h1 className="mt-2 text-3xl font-extrabold leading-[1.1] tracking-[-0.035em] text-white sm:text-[2.6rem]">{name}</h1>
          <p className="mt-2 text-[15px] text-white/70">{subtitle}</p>

          <div className="mt-7">
            {todo.length === 0 ? (
              <p className="inline-flex items-center gap-2 rounded-full bg-white/10 px-4 py-2 text-sm font-medium text-white/85">
                <IconCircleCheck size={19} className="text-[#6fe0a0]" />{t("todoEmpty")}
              </p>
            ) : (
              <ul className="rise-list grid max-w-2xl gap-2.5 sm:grid-cols-2">
                {todo.map(({ key, href, count }, i) => (
                  <li key={key} style={{ "--i": i + 3 } as React.CSSProperties} className="last:odd:sm:col-span-2">
                    <Link
                      href={href}
                      className="group flex h-full items-center gap-3.5 rounded bg-white/[0.09] px-4 py-3 outline-none ring-1 ring-white/10 transition-[background-color,transform] duration-300 hover:-translate-y-0.5 hover:bg-white/[0.16] focus-visible:ring-2 focus-visible:ring-sidebar-accent"
                    >
                      <CountUp value={count} className="min-w-8 text-3xl font-extrabold tracking-tight text-sidebar-accent" />
                      <span className="min-w-0 flex-1 text-sm leading-snug text-white/90">{t(`todoItem.${key}`)}</span>
                      <IconArrowRight size={16} className="shrink-0 text-white/60 transition-transform duration-300 group-hover:translate-x-1 group-hover:text-white" />
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>

        {kpi && kpi.categories.length > 0 ? (
          <Link href="/dashboard/my-kpi" aria-label={t("openKpi")} className="group mx-auto rounded-full text-white outline-none transition-transform duration-500 hover:scale-[1.03] focus-visible:ring-2 focus-visible:ring-sidebar-accent lg:mx-0">
            <ScoreRing
              size={248}
              mark={kpi.minimal_score}
              parts={kpi.categories.map((c) => ({ key: c.id, label: c.code ? tc(c.code) : c.name, value: c.awarded, max: c.max_score, color: categoryColor(c.code) }))}
            >
              <CountUp value={kpi.total_score} className="text-[3.4rem] font-extrabold leading-none tracking-[-0.05em] text-white" />
              <span className="mt-1.5 text-sm text-white/70">{t("ofMax", { max: fmtScore(kpi.total_max) })}</span>
              {kpi.performance_group && <span className="mt-2 rounded-full bg-white/[0.12] px-3 py-1 text-xs font-semibold text-sidebar-accent">{tk(`group.${kpi.performance_group}`)}</span>}
            </ScoreRing>
          </Link>
        ) : overview && totalDocs > 0 ? (
          <div className="mx-auto lg:mx-0">
            <ScoreRing size={232} parts={docs.filter((d) => d.total > 0).map((d) => ({ key: d.category_code, label: tc(d.category_code), value: d.scored, max: d.total, color: categoryColor(d.category_code) }))}>
              <CountUp value={Math.round((scoredDocs / totalDocs) * 100)} className="text-[3.2rem] font-extrabold leading-none tracking-[-0.05em] text-white after:content-['%'] after:text-2xl after:text-white/60" />
              <span className="mt-1.5 max-w-36 text-sm leading-snug text-white/70">{t("scoredShare", { done: scoredDocs, total: totalDocs })}</span>
            </ScoreRing>
          </div>
        ) : null}
      </div>
    </section>
  );
}
