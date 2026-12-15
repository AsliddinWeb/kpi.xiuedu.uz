"use client";

import { useEffect, type ReactNode } from "react";
import { useActiveBox } from "./useActiveBox";

export type SegmentedItem<T extends string> = { value: T; label: ReactNode; count?: number };

export default function Segmented<T extends string>({
  items,
  value,
  onChange,
  label,
}: {
  items: SegmentedItem<T>[];
  value: T;
  onChange: (value: T) => void;
  label: string;
}) {
  const [list, box] = useActiveBox<HTMLDivElement>(`${value}:${items.map((i) => i.count ?? "").join()}`);
  // Tor ekranda tanlangan bo'lim ko'rinadigan joyga suriladi (sahifaning o'zi qimirlamaydi).
  useEffect(() => {
    const row = list.current;
    const active = row?.querySelector<HTMLElement>("[data-active=true]");
    if (row && active) row.scrollLeft = active.offsetLeft - (row.clientWidth - active.offsetWidth) / 2;
  }, [value, list]);

  return (
    <div ref={list} role="tablist" aria-label={label} className="relative flex w-fit max-w-full gap-1 overflow-x-auto rounded bg-surface p-1 shadow-sm">
      {box && <span aria-hidden className="absolute left-0 top-0 rounded-[10px] bg-accent shadow-[0_6px_14px_-8px_var(--accent)] transition-[transform,width] duration-300" style={box} />}
      {items.map((item) => (
        <button
          key={item.value}
          type="button"
          role="tab"
          aria-selected={item.value === value}
          data-active={item.value === value}
          onClick={() => onChange(item.value)}
          className={`relative flex h-9 shrink-0 items-center gap-1.5 whitespace-nowrap rounded-[10px] px-3.5 text-[13px] font-semibold outline-none transition-colors duration-200 focus-visible:ring-2 focus-visible:ring-accent ${
            item.value === value ? `text-white dark:text-[#0e0c18] ${box ? "" : "bg-accent"}` : "text-text-2 hover:text-text-1"
          }`}
        >
          {item.label}
          {item.count != null && item.count > 0 && (
            <span className={`rounded-full px-1.5 text-[11px] leading-[18px] ${item.value === value ? "bg-white/25" : "bg-surface-alt"}`}>
              {item.count}
            </span>
          )}
        </button>
      ))}
    </div>
  );
}
