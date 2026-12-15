"use client";

export default function CodeInput({
  value,
  onChange,
  onComplete,
  label,
  autoFocus = false,
}: {
  value: string;
  onChange: (value: string) => void;
  onComplete?: (value: string) => void;
  label: string;
  autoFocus?: boolean;
}) {
  return (
    <input
      aria-label={label}
      placeholder="000000"
      inputMode="numeric"
      autoComplete="one-time-code"
      autoFocus={autoFocus}
      data-autofocus
      maxLength={6}
      value={value}
      onChange={(e) => {
        const digits = e.target.value.replace(/\D/g, "").slice(0, 6);
        onChange(digits);
        if (digits.length === 6) onComplete?.(digits);
      }}
      className="w-full rounded-sm border border-border bg-bg py-3 text-center text-2xl font-semibold tracking-[0.45em] text-text-1 outline-none transition-colors placeholder:text-text-3/50 focus:border-accent focus:ring-2 focus:ring-accent/20"
    />
  );
}
