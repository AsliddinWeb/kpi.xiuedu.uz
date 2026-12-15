import type { ReactNode } from "react";
import type { Icon } from "@/components/icons";
import { tone } from "@/lib/tones";

export const inputClass =
  "w-full rounded-sm border border-border bg-surface px-3.5 py-2.5 text-sm text-text-1 outline-none transition-[border-color,box-shadow] duration-200 placeholder:text-text-3 hover:border-text-3/60 focus:border-accent focus:ring-4 focus:ring-accent/15 disabled:opacity-60";

export function Field({ label, hint, error, children }: { label: ReactNode; hint?: ReactNode; error?: string | null; children: ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-[13px] font-medium text-text-2">{label}</span>
      {children}
      {error ? (
        <span className="mt-1 block text-xs text-danger">{error}</span>
      ) : (
        hint && <span className="mt-1 block text-xs text-text-3">{hint}</span>
      )}
    </label>
  );
}

const PILL = {
  neutral: "bg-surface-alt text-text-2",
  accent: "bg-accent-soft text-accent",
  success: "bg-success-soft text-success",
  warning: "bg-warning-soft text-warning",
  danger: "bg-danger-soft text-danger",
};
export type Tone = keyof typeof PILL;

export function Pill({ tone = "neutral", icon: IconCmp, children }: { tone?: Tone; icon?: Icon; children: ReactNode }) {
  const long = typeof children === "string" && children.length > 28; // tor ekranda kartadan chiqib ketmasin
  return (
    <span className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-semibold ${long ? "max-w-full leading-snug" : "whitespace-nowrap leading-none"} ${PILL[tone]}`}>
      {IconCmp && <IconCmp size={13} />}
      {children}
    </span>
  );
}

const BAR = { tone: "bg-tone", accent: "bg-accent", success: "bg-success", warning: "bg-warning", danger: "bg-danger", neutral: "bg-text-3" };

export function Progress({ value, max, tone = "accent", className = "h-1.5" }: { value: number; max: number; tone?: Tone | "tone"; className?: string }) {
  const percent = max > 0 ? Math.min(100, (value / max) * 100) : 0;
  return (
    <div className={`overflow-hidden rounded-full bg-surface-alt ${className}`} role="progressbar" aria-valuenow={value} aria-valuemin={0} aria-valuemax={max}>
      <div className={`grow-x h-full rounded-full transition-[width] duration-700 ${BAR[tone]}`} style={{ width: `${percent}%` }} />
    </div>
  );
}

const AVATAR_COLORS = ["methodical", "science", "international", "social", "leadership"];
const avatarColor = (name: string) => `var(--c-${AVATAR_COLORS[[...name].reduce((n, c) => n + c.charCodeAt(0), 0) % AVATAR_COLORS.length]})`;

/** Ikki tusli ikon o'z rangidagi plitkada; `color` berilmasa ota elementning --tone rangi olinadi. */
export function IconTile({ icon: IconCmp, color, size = 44 }: { icon: Icon; color?: string; size?: number }) {
  return (
    <span className="icon-tile flex shrink-0 items-center justify-center" style={{ width: size, height: size, borderRadius: size * 0.32, ...(color && tone(color)) }}>
      <IconCmp size={Math.round(size * 0.54)} />
    </span>
  );
}

export function Avatar({ name, src, size = 40 }: { name: string; src?: string | null; size?: number }) {
  const initials = name.split(/\s+/).slice(0, 2).map((w) => w[0] ?? "").join("").toUpperCase();
  return src ? (
    // eslint-disable-next-line @next/next/no-img-element
    <img src={src} alt="" width={size} height={size} referrerPolicy="no-referrer" className="shrink-0 object-cover ring-1 ring-black/10 dark:ring-white/10" style={{ width: size, height: size, borderRadius: size * 0.32 }} />
  ) : (
    <span
      aria-hidden
      className="flex shrink-0 items-center justify-center bg-tone/15 font-bold"
      style={{ color: "color-mix(in oklab, var(--tone) 78%, var(--text-1))", width: size, height: size, borderRadius: size * 0.32, fontSize: Math.round(size * 0.36), ...tone(avatarColor(name)) }}
    >
      {initials}
    </span>
  );
}

export function EmptyState({ icon: IconCmp, title, hint, children }: { icon: Icon; title: string; hint?: string; children?: ReactNode }) {
  return (
    <div className="flex flex-col items-center px-6 py-14 text-center">
      <IconTile icon={IconCmp} size={64} />
      <p className="mt-4 text-[15px] font-semibold text-text-1">{title}</p>
      {hint && <p className="mt-1 max-w-sm text-sm text-text-2">{hint}</p>}
      {children && <div className="mt-4">{children}</div>}
    </div>
  );
}

export function Card({ className = "", children }: { className?: string; children: ReactNode }) {
  return <section className={`rounded-lg bg-surface shadow-soft ${className}`}>{children}</section>;
}

export function PageHeader({ title, hint, children }: { title: string; hint?: ReactNode; children?: ReactNode }) {
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div className="min-w-0">
        <h1 className="text-2xl font-extrabold tracking-[-0.03em] text-text-1 lg:text-[1.9rem] lg:leading-tight">{title}</h1>
        {hint && <p className="mt-1.5 max-w-2xl text-pretty text-[15px] leading-relaxed text-text-2">{hint}</p>}
      </div>
      {children && <div className="flex flex-wrap items-center gap-2">{children}</div>}
    </header>
  );
}

const NOTICE = {
  neutral: "border-border bg-surface-alt text-text-2",
  accent: "border-accent/25 bg-accent-soft text-text-1",
  success: "border-success/25 bg-success-soft text-text-1",
  warning: "border-warning/30 bg-warning-soft text-text-1",
  danger: "border-danger/25 bg-danger-soft text-text-1",
};

export function Notice({ tone = "neutral", icon: IconCmp, children, action }: { tone?: Tone; icon: Icon; children: ReactNode; action?: ReactNode }) {
  return (
    <div className={`flex items-start gap-2.5 rounded border px-4 py-3.5 text-sm leading-relaxed ${NOTICE[tone]}`}>
      <IconCmp size={20} className="mt-px shrink-0" />
      <div className="min-w-0 flex-1">{children}</div>
      {action}
    </div>
  );
}
