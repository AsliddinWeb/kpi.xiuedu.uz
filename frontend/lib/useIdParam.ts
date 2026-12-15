"use client";

import { usePathname, useSearchParams } from "next/navigation";
import { useCallback } from "react";

/** Havoladagi `?name=ID`. Ishlatilgach manzildan olib tashlanadi, shunda o'sha xabar ikkinchi marta bosilsa ham ochiladi. */
export function useIdParam(name: string): [number | null, () => void] {
  const params = useSearchParams();
  const path = usePathname();
  const id = Number(params.get(name)) || null;
  const clear = useCallback(() => {
    const rest = new URLSearchParams(window.location.search);
    if (!rest.has(name)) return;
    rest.delete(name);
    window.history.replaceState(null, "", rest.size ? `${path}?${rest}` : path);
  }, [name, path]);
  return [id, clear];
}
