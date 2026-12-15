"use client";

import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { IconArrowRight } from "@/components/icons";
import Button from "@/components/ui/Button";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/client";
import { currentAcademicYear } from "@/lib/format";
import { SECTIONS, tone } from "@/lib/tones";

const ORDER = ["teaching", "methodical", "research", "mentoring", "development"] as const;

export default function StartPlan() {
  const t = useTranslations("workPlan");
  const router = useRouter();
  const toast = useToast();
  const [busy, setBusy] = useState(false);

  async function start() {
    setBusy(true);
    try {
      await api("/work-plans", { method: "POST", json: { period: currentAcademicYear() } });
      router.refresh();
    } catch (error) {
      toast.fail(error);
      setBusy(false);
    }
  }

  return (
    <div>
      <section className="ink-panel rounded-xl p-7 shadow-lift sm:p-10">
        <p className="text-[15px] font-medium text-sidebar-accent">{t("planFor", { period: currentAcademicYear() })}</p>
        <h1 className="mt-2 max-w-2xl text-3xl font-extrabold leading-[1.12] tracking-[-0.035em] sm:text-[2.5rem]">{t("startTitle")}</h1>
        <p className="mt-3 max-w-xl text-[15px] leading-relaxed text-white/75">{t("startText")}</p>
        <Button onClick={start} busy={busy} className="mt-7 !bg-sidebar-accent !text-[#2b1c05] !shadow-none">{t("start")}<IconArrowRight size={16} className="transition-transform group-hover:translate-x-1" /></Button>
      </section>
      <ul className="rise-list mt-5 grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
        {ORDER.map((code, i) => {
          const SectionIcon = SECTIONS[code].icon;
          return (
            <li key={code} style={{ ...tone(SECTIONS[code].color), "--i": i + 2 } as React.CSSProperties} className="group lift rounded-lg bg-surface p-5 shadow-soft">
              <span className="icon-tile flex h-12 w-12 items-center justify-center rounded-[15px]"><SectionIcon size={26} /></span>
              <h2 className="mt-4 text-[15px] font-bold leading-snug text-text-1">{t(`section.${code}`)}</h2>
              <p className="mt-1.5 text-[13px] leading-relaxed text-text-2">{t(`sectionHint.${code}`)}</p>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
