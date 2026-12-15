import type { Icon } from "@/components/icons";
import { IconLoader2 } from "@/components/icons";
import type { ButtonHTMLAttributes } from "react";

const TONES = {
  primary: "bg-accent text-white shadow-[inset_0_1px_0_rgba(255,255,255,0.22),0_8px_18px_-10px_var(--accent)] hover:brightness-110 dark:text-[#0e0c18]",
  success: "bg-success text-white shadow-[inset_0_1px_0_rgba(255,255,255,0.22),0_8px_18px_-10px_var(--success)] hover:brightness-110 dark:text-[#0e0c18]",
  danger: "bg-danger text-white shadow-[inset_0_1px_0_rgba(255,255,255,0.22),0_8px_18px_-10px_var(--danger)] hover:brightness-110 dark:text-[#0e0c18]",
  tone: "bg-tone/10 text-tone hover:bg-tone hover:text-white dark:hover:text-[#0e0c18]",
  outline: "bg-surface text-text-1 shadow-sm hover:bg-surface-alt hover:shadow-soft",
  ghost: "text-text-2 hover:bg-surface-alt hover:text-text-1",
  "danger-ghost": "text-danger hover:bg-danger-soft",
};

export default function Button({
  tone = "primary",
  size = "md",
  icon: IconCmp,
  busy = false,
  className = "",
  children,
  disabled,
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  tone?: keyof typeof TONES;
  size?: "sm" | "md";
  icon?: Icon;
  busy?: boolean;
}) {
  return (
    <button
      type="button"
      {...rest}
      disabled={disabled || busy}
      className={`group inline-flex shrink-0 items-center justify-center gap-1.5 whitespace-nowrap rounded-sm font-semibold outline-none transition-[filter,background-color,box-shadow,transform] duration-200 focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-surface active:scale-[0.97] disabled:pointer-events-none disabled:opacity-50 ${
        size === "sm" ? "h-9 px-3.5 text-[13px]" : "h-11 px-5 text-sm"
      } ${TONES[tone]} ${className}`}
    >
      {busy ? <IconLoader2 size={16} className="animate-spin" /> : IconCmp && <IconCmp size={size === "sm" ? 16 : 18} />}
      {children}
    </button>
  );
}
