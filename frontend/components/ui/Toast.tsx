"use client";

import { IconAlertTriangle, IconCircleCheck, IconX } from "@/components/icons";
import { useTranslations } from "next-intl";
import { createContext, useCallback, useContext, useMemo, useRef, useState, type ReactNode } from "react";
import { ApiError } from "@/lib/client";

type Toast = { id: number; tone: "success" | "danger"; text: string };
const ToastContext = createContext<{ ok: (text: string) => void; warn: (text: string) => void; fail: (error: unknown) => void } | null>(null);

export function useToast() {
  const value = useContext(ToastContext);
  if (!value) throw new Error("ToastProvider yo'q");
  return value;
}

export function ToastProvider({ children }: { children: ReactNode }) {
  const t = useTranslations("ui");
  const [toasts, setToasts] = useState<Toast[]>([]);
  const nextId = useRef(1);

  const push = useCallback((tone: Toast["tone"], text: string) => {
    const id = nextId.current++;
    setToasts((list) => [...list.filter((x) => x.text !== text).slice(-2), { id, tone, text }]); // bir xil xabar ustma-ust chiqmaydi
    setTimeout(() => setToasts((list) => list.filter((x) => x.id !== id)), tone === "danger" ? 7000 : 4000);
  }, []);

  const value = useMemo(
    () => ({
      ok: (text: string) => push("success", text),
      warn: (text: string) => push("danger", text),
      fail: (error: unknown) => {
        const status = error instanceof ApiError ? error.status : -1;
        const text = error instanceof Error && error.message && error instanceof ApiError ? error.message : "";
        push("danger", text || t(status === 0 ? "networkError" : status === 422 ? "invalidInput" : "genericError"));
      },
    }),
    [push, t],
  );

  return (
    <ToastContext.Provider value={value}>
      {children}
      {/* Amal tugmalari kompyuterda o'ngda, telefonda pastda turadi: xabar ularni yopmasligi uchun aksi tomonda chiqadi. */}
      <div aria-live="polite" className="pointer-events-none fixed inset-x-3 top-3 z-[60] flex flex-col items-center gap-2 lg:inset-x-auto lg:bottom-6 lg:left-6 lg:top-auto lg:items-start">
        {toasts.map(({ id, tone, text }) => (
          <div key={id} className="pointer-events-auto flex max-w-sm animate-slide-in items-start gap-2.5 rounded bg-surface py-3.5 pl-4 pr-2 text-sm font-medium text-text-1 shadow-lg">
            {tone === "success" ? (
              <IconCircleCheck size={19} className="mt-px shrink-0 text-success" />
            ) : (
              <IconAlertTriangle size={19} className="mt-px shrink-0 text-danger" />
            )}
            <span className="min-w-0 flex-1 break-words">{text}</span>
            <button type="button" aria-label={t("close")} onClick={() => setToasts((list) => list.filter((x) => x.id !== id))} className="-my-2.5 flex h-10 w-10 shrink-0 items-center justify-center rounded-sm text-text-3 hover:bg-surface-alt hover:text-text-1"><IconX size={16} /></button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}
