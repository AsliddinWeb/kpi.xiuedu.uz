"use client";

import { IconChevronLeft, IconChevronRight } from "@/components/icons";
import { useTranslations } from "next-intl";

/** 1 … 4 5 [6] 7 8 … 20: boshi, oxiri va joriy sahifa atrofi; qolgani "…" bilan qisqaradi. */
function pages(current: number, count: number): (number | null)[] {
  const keep = new Set([1, count, current - 1, current, current + 1].filter((p) => p >= 1 && p <= count));
  const out: (number | null)[] = [];
  let last = 0;
  for (const p of [...keep].sort((a, b) => a - b)) {
    if (p - last === 2) out.push(last + 1);
    else if (p - last > 2) out.push(null);
    out.push(p);
    last = p;
  }
  return out;
}

export default function Pager({ page, size, total, onPage }: { page: number; size: number; total: number; onPage: (page: number) => void }) {
  const t = useTranslations("ui");
  const count = Math.max(1, Math.ceil(total / size));
  const from = total ? (page - 1) * size + 1 : 0;
  const to = Math.min(total, page * size);
  const cell = "flex h-9 min-w-9 items-center justify-center rounded-[10px] px-2 text-[13px] font-semibold tabular-nums transition-colors duration-200 outline-none focus-visible:ring-2 focus-visible:ring-accent";

  return (
    <nav aria-label={t("pagination")} className="flex flex-wrap items-center justify-between gap-3">
      <p className="text-xs text-text-2 tabular-nums">{t("range", { from, to, total })}</p>
      {count > 1 && (
        <div className="flex items-center gap-1">
          <button type="button" aria-label={t("prevPage")} disabled={page <= 1} onClick={() => onPage(page - 1)} className={`${cell} text-text-2 hover:bg-surface-alt hover:text-text-1 disabled:pointer-events-none disabled:opacity-40`}>
            <IconChevronLeft size={16} />
          </button>
          {pages(page, count).map((p, i) =>
            p === null ? (
              <span key={`gap${i}`} aria-hidden className="px-1 text-text-3">…</span>
            ) : (
              <button
                key={p}
                type="button"
                aria-current={p === page ? "page" : undefined}
                aria-label={t("pageN", { n: p })}
                onClick={() => onPage(p)}
                className={`${cell} ${p === page ? "bg-accent text-white shadow-[0_6px_14px_-8px_var(--accent)] dark:text-[#0e0c18]" : "text-text-2 hover:bg-surface-alt hover:text-text-1"}`}
              >
                {p}
              </button>
            ),
          )}
          <button type="button" aria-label={t("nextPage")} disabled={page >= count} onClick={() => onPage(page + 1)} className={`${cell} text-text-2 hover:bg-surface-alt hover:text-text-1 disabled:pointer-events-none disabled:opacity-40`}>
            <IconChevronRight size={16} />
          </button>
        </div>
      )}
    </nav>
  );
}
