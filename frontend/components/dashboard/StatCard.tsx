import type { ReactNode } from "react";
import Link from "next/link";
import { IconChevronRight, type Icon } from "@/components/icons";
import CountUp from "@/components/ui/CountUp";
import { IconTile } from "@/components/ui/kit";
import { tone as toneStyle } from "@/lib/tones";

export default function StatCard({
  title,
  value,
  hint,
  icon,
  color = "var(--accent)",
  href,
}: {
  title: string;
  value: ReactNode;
  hint?: string;
  icon: Icon;
  color?: string;
  href?: string;
}) {
  const body = (
    <>
      <span className="flex items-start justify-between gap-2">
        <IconTile icon={icon} size={46} />
        {href && <IconChevronRight size={16} className="mt-1 text-text-3 transition-transform duration-300 group-hover:translate-x-1" />}
      </span>
      <span className="mt-5 block text-[2rem] font-extrabold leading-none tracking-[-0.04em] text-text-1">
        {typeof value === "number" ? <CountUp value={value} /> : value}
      </span>
      <span className="mt-2 block text-sm font-medium text-text-2">{title}</span>
      {hint && <span className="mt-0.5 block text-xs text-text-3">{hint}</span>}
    </>
  );
  const className = "group lift block rounded-lg bg-surface p-5 shadow-soft";
  return href ? <Link href={href} style={toneStyle(color)} className={className}>{body}</Link> : <div style={toneStyle(color)} className={className}>{body}</div>;
}
