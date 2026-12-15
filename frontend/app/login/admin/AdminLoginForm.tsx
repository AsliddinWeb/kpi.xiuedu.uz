"use client";

import { IconEye, IconEyeOff } from "@/components/icons";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { useState, type FormEvent } from "react";
import TotpStep from "@/components/auth/TotpStep";
import Button from "@/components/ui/Button";
import { Field, inputClass } from "@/components/ui/kit";
import { api, ApiError, safeNext } from "@/lib/client";

export default function AdminLoginForm({ next }: { next?: string }) {
  const t = useTranslations("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [visible, setVisible] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [step, setStep] = useState<"password" | "totp">("password");

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const { status } = await api<{ status: "ok" | "totp_required" }>("/auth/login", { method: "POST", json: { email, password } });
      if (status === "ok") {
        window.location.assign(safeNext(next));
        return;
      }
      setPassword("");
      setStep("totp");
    } catch (err) {
      setError((err instanceof ApiError && err.message) || t("genericError"));
    }
    setBusy(false);
  }

  return (
    <div className="w-full max-w-[26rem] animate-fade-up">
      <div className="mb-6">
        <h1 className="text-3xl font-extrabold tracking-[-0.035em] text-text-1">{step === "totp" ? t("totpHeading") : t("adminHeading")}</h1>
        {step === "password" && <p className="mt-2 text-[15px] leading-relaxed text-text-2">{t("adminSubheading")}</p>}
      </div>

      <div className="rounded-lg bg-surface p-6 shadow-soft sm:p-7">
        {error && <p role="alert" className="mb-5 rounded-sm bg-danger-soft px-3 py-2.5 text-sm text-danger">{error}</p>}
        {step === "totp" ? (
          <TotpStep
            next={next}
            onExpired={(message) => {
              setError(message || null);
              setStep("password");
            }}
          />
        ) : (
          <form onSubmit={submit} className="space-y-4">
            <Field label={t("email")}>
              <input type="email" required autoFocus autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} className={`${inputClass} h-11`} />
            </Field>
            <Field label={t("password")}>
              <span className="relative block">
                <input
                  type={visible ? "text" : "password"}
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className={`${inputClass} h-11 pr-11`}
                />
                <button
                  type="button"
                  onClick={() => setVisible(!visible)}
                  aria-label={visible ? t("hidePassword") : t("showPassword")}
                  className="absolute inset-y-0 right-0 flex w-11 items-center justify-center text-text-3 hover:text-text-1"
                >
                  {visible ? <IconEyeOff size={18} /> : <IconEye size={18} />}
                </button>
              </span>
            </Field>
            <Button type="submit" busy={busy} className="!h-11 w-full">{t("submit")}</Button>
          </form>
        )}
      </div>
      {step === "password" && (
        <p className="mt-5 text-center text-sm text-text-2">
          <Link href="/login" className="underline-offset-4 hover:text-text-1 hover:underline">{t("hemisLogin")}</Link>
        </p>
      )}
    </div>
  );
}
