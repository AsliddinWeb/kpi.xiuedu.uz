"use client";

import { IconArrowRight, IconSchool, IconShieldLock } from "@/components/icons";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { useState } from "react";
import TotpStep from "@/components/auth/TotpStep";

export default function LoginForm({ hemisError, totp, next }: { hemisError?: string; totp: boolean; next?: string }) {
  const t = useTranslations("login");
  const key = hemisError ? `hemisErrors.${hemisError.replace(/^hemis_/, "")}` : null;
  const [error, setError] = useState<string | null>(key ? (t.has(key) ? t(key) : t("hemisErrors.failed")) : null);
  const [step, setStep] = useState<"start" | "totp">(totp ? "totp" : "start");

  return (
    <div className="w-full max-w-[26rem] animate-fade-up">
      <div className="mb-6">
        <h1 className="text-3xl font-extrabold tracking-[-0.035em] text-text-1">{step === "totp" ? t("totpHeading") : t("heading")}</h1>
        {step === "start" && <p className="mt-2 text-[15px] leading-relaxed text-text-2">{t("hemisIntro")}</p>}
      </div>

      <div className="space-y-5 rounded-lg bg-surface p-6 shadow-soft sm:p-7">
        {error && <p role="alert" className="rounded-sm bg-danger-soft px-3 py-2.5 text-sm text-danger">{error}</p>}
        {step === "totp" ? (
          <TotpStep
            next={next}
            onExpired={(message) => {
              setError(message || null);
              setStep("start");
            }}
          />
        ) : (
          <>
            <a
              href="/api/v1/auth/hemis/login"
              className="group flex h-14 w-full items-center justify-center gap-2.5 rounded-sm bg-accent text-base font-semibold text-white shadow-[0_14px_28px_-14px_var(--accent)] outline-none transition-[filter,transform] duration-300 hover:-translate-y-0.5 hover:brightness-110 dark:text-[#0e0c18] focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 active:scale-[0.98]"
            >
              <IconSchool size={24} />
              {t("hemisLogin")}
              <IconArrowRight size={17} className="transition-transform group-hover:translate-x-1" />
            </a>
            <p className="text-center text-[13px] leading-relaxed text-text-2">{t("hemisHint")}</p>
          </>
        )}
      </div>
      {step === "start" && (
        <Link
          href={next ? `/login/admin?next=${encodeURIComponent(next)}` : "/login/admin"}
          className="group mt-4 flex h-12 w-full items-center justify-center gap-2.5 rounded bg-surface text-sm font-semibold text-text-1 shadow-sm outline-none transition-shadow duration-300 hover:shadow-soft focus-visible:ring-2 focus-visible:ring-accent"
        >
          <IconShieldLock size={20} className="text-text-2" />
          {t("localLogin")}
        </Link>
      )}
    </div>
  );
}
