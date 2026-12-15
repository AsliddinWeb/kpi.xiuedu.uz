"use client";

import { useEffect, useLayoutEffect, useRef } from "react";
import { fmtScore } from "@/lib/format";

let hydrated = false;
const useIsoLayoutEffect = typeof window === "undefined" ? useEffect : useLayoutEffect;

/** Son eski qiymatidan yangisiga silliq o'tadi. Sahifa birinchi ochilganda serverdan kelgan son o'z joyida qoladi. */
export default function CountUp({ value, className }: { value: number; className?: string }) {
  const node = useRef<HTMLSpanElement>(null);
  const shown = useRef<number | null>(null);

  useIsoLayoutEffect(() => {
    const from = shown.current ?? (hydrated ? 0 : value);
    hydrated = true;
    if (from === value || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      shown.current = value;
      if (node.current) node.current.textContent = fmtScore(value);
      return;
    }
    const start = performance.now();
    const digits = Number.isInteger(value) ? 0 : 1;
    let frame = 0;
    const tick = (now: number) => {
      const p = Math.min(1, (now - start) / 900);
      const current = from + (value - from) * (1 - (1 - p) ** 4);
      shown.current = p === 1 ? value : current;
      if (node.current) node.current.textContent = fmtScore(p === 1 ? value : Number(current.toFixed(digits)));
      if (p < 1) frame = requestAnimationFrame(tick);
    };
    tick(start);
    return () => cancelAnimationFrame(frame);
  }, [value]);

  return <span ref={node} className={className}>{fmtScore(value)}</span>;
}
