"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { useState } from "react";
import { IconChevronRight, IconFlag3, IconSearch } from "@/components/icons";
import { useLiveReload } from "@/components/live/LiveProvider";
import { Avatar, Card, EmptyState, inputClass, Progress } from "@/components/ui/kit";
import Segmented from "@/components/ui/Segmented";
import { api } from "@/lib/client";
import { fmtScore } from "@/lib/format";
import type { PlanRow } from "@/lib/workPlans";
import PlanStatusPill from "./status";
import { plain } from "@/lib/search";

const FILTERS = {
  all: () => true,
  waiting: (r: PlanRow) => r.waiting,
  running: (r: PlanRow) => r.status === "approved" || r.status === "reported" || r.status === "closed",
  missing: (r: PlanRow) => r.plan_id === null || r.status === "draft" || r.status === "returned",
};
type Filter = keyof typeof FILTERS;

export default function TeamPlans({ initial }: { initial: PlanRow[] }) {
  const t = useTranslations("workPlan");
  const [rows, setRows] = useState(initial);
  const [filter, setFilter] = useState<Filter>(initial.some((r) => r.waiting) ? "waiting" : "all");
  const [query, setQuery] = useState("");
  useLiveReload(() => {
    api<PlanRow[]>("/work-plans").then(setRows).catch(() => {});
  });

  const q = plain(query);
  const shown = rows.filter((r) => FILTERS[filter](r) && (!q || plain(`${r.full_name} ${r.department ?? ""}`).includes(q)));

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Segmented label={t("filter")} value={filter} onChange={setFilter} items={(Object.keys(FILTERS) as Filter[]).map((value) => ({ value, label: t(`filters.${value}`), count: rows.filter(FILTERS[value]).length }))} />
        <div className="relative w-full sm:w-72">
          <IconSearch size={17} className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-text-3" />
          <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder={t("searchTeacher")} aria-label={t("searchTeacher")} className={`${inputClass} pl-10`} />
        </div>
      </div>
      <Card className="overflow-hidden">
        {shown.length === 0 ? (
          <EmptyState icon={IconFlag3} title={t(filter === "waiting" ? "nothingWaiting" : "nobody")} />
        ) : (
          <ul key={filter} className="rise-list p-2">
            {shown.map((r, i) => {
              const body = (
                <>
                  <Avatar name={r.full_name} src={r.picture_url} size={44} />
                  <span className="min-w-0 flex-1 basis-52">
                    <span className="block truncate text-[15px] font-semibold text-text-1">{r.full_name}</span>
                    <span className="block truncate text-[13px] text-text-2">{[r.position, r.department].filter(Boolean).join(", ")}</span>
                  </span>
                  {r.plan_id && ["approved", "reported", "closed"].includes(r.status ?? "") && (
                    <span className="hidden w-64 items-center gap-3 text-[13px] text-text-2 lg:flex">
                      <span className="w-20 shrink-0">{fmtScore(r.teaching_hours)} {t("hourUnit")}</span>
                      <Progress value={r.percent} max={100} tone={r.percent >= 100 ? "success" : "accent"} className="h-2 flex-1" />
                      <b className="w-10 text-right text-text-1">{r.percent}%</b>
                    </span>
                  )}
                  <PlanStatusPill status={r.status} />
                  {r.plan_id ? <IconChevronRight size={16} className="text-text-3 transition-transform duration-300 group-hover:translate-x-1" /> : <span className="w-4" />}
                </>
              );
              const className = "group flex flex-wrap items-center gap-x-4 gap-y-2 rounded px-3 py-3 sm:flex-nowrap";
              return (
                <li key={r.user_id} style={{ "--i": Math.min(i, 10) } as React.CSSProperties}>
                  {r.plan_id ? <Link href={`/dashboard/work-plan/${r.plan_id}`} className={`${className} transition-colors hover:bg-surface-alt`}>{body}</Link> : <div className={className}>{body}</div>}
                </li>
              );
            })}
          </ul>
        )}
      </Card>
    </div>
  );
}
