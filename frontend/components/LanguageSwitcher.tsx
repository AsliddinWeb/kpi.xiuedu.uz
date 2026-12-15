"use client";

import { IconCheck, IconWorld } from "@/components/icons";
import { useLocale, useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { LOCALE_COOKIE, locales } from "@/i18n/config";

const LABELS: Record<string, string> = {
  uz: "O'zbek",
  ru: "Русский",
  en: "English",
};

const CODES: Record<string, string> = {
  uz: "UZ",
  ru: "RU",
  en: "EN",
};

export default function LanguageSwitcher() {
  const locale = useLocale();
  const t = useTranslations("topbar");
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    }
    function handleEscape(event: KeyboardEvent) {
      if (event.key !== "Escape") return;
      setOpen(false);
      buttonRef.current?.focus();
    }
    if (!open) return;
    document.addEventListener("mousedown", handleClickOutside);
    document.addEventListener("keydown", handleEscape);
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
      document.removeEventListener("keydown", handleEscape);
    };
  }, [open]);

  function switchTo(nextLocale: string) {
    document.cookie = `${LOCALE_COOKIE}=${nextLocale}; path=/; max-age=31536000`;
    setOpen(false);
    router.refresh();
  }

  return (
    <div className="relative" ref={containerRef}>
      <button
        ref={buttonRef}
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="group flex h-10 items-center gap-1.5 rounded-full px-2.5 text-sm text-text-2 hover:bg-surface-alt hover:text-text-1"
        aria-label={t("language")}
        aria-expanded={open}
      >
        <IconWorld size={21} />
        <span className="text-xs font-medium uppercase">{CODES[locale]}</span>
      </button>

      {open && (
        <div className="absolute right-0 top-full z-30 mt-2 w-40 animate-dialog overflow-hidden rounded bg-surface py-1.5 shadow-lg">
          {locales.map((code) => (
            <button
              key={code}
              type="button"
              onClick={() => switchTo(code)}
              className="flex w-full items-center justify-between px-3 py-2.5 text-sm text-text-1 hover:bg-surface-alt"
            >
              {LABELS[code]}
              {code === locale && <IconCheck size={14} className="text-accent" />}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
