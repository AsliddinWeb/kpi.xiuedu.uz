"use client";

import { IconX } from "@/components/icons";
import { useTranslations } from "next-intl";
import { useEffect, useRef, useSyncExternalStore, type ReactNode } from "react";
import { createPortal } from "react-dom";

let openCount = 0;

type Props = { title: ReactNode; onClose: () => void; variant?: "drawer" | "dialog"; wide?: boolean; children: ReactNode };

const noop = () => () => {};

/** Yon panel (drawer) yoki markaziy oyna (dialog). Havola orqali ochiq holda kelsa ham faqat brauzerda chiziladi. */
export default function Overlay(props: Props) {
  const inBrowser = useSyncExternalStore(noop, () => true, () => false);
  return inBrowser ? <Panel {...props} /> : null;
}

/** Esc, fokusni ushlab turish va fonni qotirish shu yerda. */
function Panel({
  title,
  onClose,
  variant = "drawer",
  wide = false,
  children,
}: Props) {
  const t = useTranslations("ui");
  const panel = useRef<HTMLDivElement>(null);
  const close = useRef(onClose);
  useEffect(() => {
    close.current = onClose;
  });

  useEffect(() => {
    const node = panel.current;
    const returnTo = document.activeElement as HTMLElement | null;
    openCount += 1;
    const level = String(openCount);
    node?.setAttribute("data-level", level);
    document.body.style.overflow = "hidden";
    (node?.querySelector<HTMLElement>("[data-autofocus]") ?? node)?.focus();

    function onKey(event: KeyboardEvent) {
      if (node?.getAttribute("data-level") !== String(openCount)) return; // faqat eng ustki oyna
      if (event.key === "Escape") close.current();
      if (event.key === "Tab" && node) {
        const items = [...node.querySelectorAll<HTMLElement>("a[href],button:not(:disabled),input:not(:disabled),select,textarea,iframe,[tabindex='0']")];
        if (!items.length) return;
        const [first, last] = [items[0], items[items.length - 1]];
        if (event.shiftKey && (document.activeElement === first || document.activeElement === node)) {
          event.preventDefault();
          last.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault();
          first.focus();
        }
      }
    }
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("keydown", onKey);
      openCount -= 1;
      if (openCount === 0) document.body.style.overflow = "";
      returnTo?.focus?.();
    };
  }, []);

  const drawer = variant === "drawer";
  return createPortal(
    <div className={`fixed inset-0 z-50 flex ${drawer ? "justify-end" : "items-center justify-center p-4"}`}>
      <div className="absolute inset-0 animate-overlay bg-[#1a1338]/50 backdrop-blur-[3px]" onClick={onClose} aria-hidden />
      <div
        ref={panel}
        role="dialog"
        aria-modal="true"
        aria-label={typeof title === "string" ? title : undefined}
        tabIndex={-1}
        className={`relative flex flex-col bg-surface shadow-lg outline-none ${
          drawer
            ? `h-full w-full animate-drawer sm:m-3 sm:h-[calc(100%-1.5rem)] sm:rounded-lg ${wide ? "max-w-3xl" : "max-w-xl"}`
            : `max-h-[90vh] w-full animate-dialog rounded-lg ${wide ? "max-w-2xl" : "max-w-md"}`
        }`}
      >
        <div className="flex items-start justify-between gap-3 px-6 pb-3 pt-5">
          <h2 className="min-w-0 text-lg font-bold tracking-tight leading-snug text-text-1">{title}</h2>
          <button
            type="button"
            onClick={onClose}
            aria-label={t("close")}
            className="-mr-2 -mt-1 flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-text-3 transition-[background-color,color,transform] duration-300 hover:rotate-90 hover:bg-surface-alt hover:text-text-1"
          >
            <IconX size={18} />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto px-6 pb-6 pt-2">{children}</div>
      </div>
    </div>,
    document.body,
  );
}
