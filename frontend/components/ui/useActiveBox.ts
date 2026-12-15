"use client";

import { useLayoutEffect, useEffect, useRef, useState } from "react";

const useIsoLayoutEffect = typeof window === "undefined" ? useEffect : useLayoutEffect;
type Box = { transform: string; width: number; height: number };

/** Faol element ortida siljib yuradigan belgi uchun: ichidagi [data-active=true] o'rnini o'lchaydi. */
export function useActiveBox<T extends HTMLElement>(dependency: unknown) {
  const ref = useRef<T>(null);
  const [box, setBox] = useState<Box | null>(null);

  useIsoLayoutEffect(() => {
    const root = ref.current;
    if (!root) return;
    const measure = () => {
      const active = root.querySelector<HTMLElement>("[data-active='true']");
      if (!active) return setBox(null);
      setBox({ transform: `translate(${active.offsetLeft}px, ${active.offsetTop}px)`, width: active.offsetWidth, height: active.offsetHeight });
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(root);
    return () => observer.disconnect();
  }, [dependency]);

  return [ref, box] as const;
}
