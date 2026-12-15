"use client";

import { IconShieldLock } from "@/components/icons";
import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import Button from "@/components/ui/Button";
import { IconTile } from "@/components/ui/kit";
import CodeInput from "@/components/ui/CodeInput";
import { api, ApiError, safeNext } from "@/lib/client";

/** Kirishning ikkinchi bosqichi: parol yoki HEMIS'dan keyin autentifikator ilovasidagi kod. */
export default function TotpStep({ next, onExpired }: { next?: string | null; onExpired: (message: string) => void }) {
  const t = useTranslations("login");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(value: string) {
    if (busy || value.length !== 6) return;
    setBusy(true);
    setError(null);
    try {
      await api("/auth/login/totp", { method: "POST", json: { code: value } });
      window.location.assign(safeNext(next));
    } catch (err) {
      const message = (err instanceof ApiError && err.message) || t("genericError");
      setBusy(false);
      setCode("");
      setError(message);
      if (err instanceof ApiError && err.status === 429) onExpired(message);
    }
  }

  return (
    <form
      onSubmit={(e: FormEvent) => {
        e.preventDefault();
        void submit(code);
      }}
      className="space-y-5"
    >
      <div className="flex flex-col items-center gap-3 text-center">
        <IconTile icon={IconShieldLock} size={60} />
        <p className="text-sm text-text-2">{t("totpIntro")}</p>
      </div>
      <CodeInput value={code} onChange={setCode} onComplete={submit} label={t("totpCode")} autoFocus />
      {error && <p role="alert" className="text-center text-sm text-danger">{error}</p>}
      <Button type="submit" busy={busy} disabled={code.length !== 6} className="w-full">{t("totpSubmit")}</Button>
      <button type="button" onClick={() => onExpired("")} className="w-full text-center text-sm text-text-2 hover:text-text-1">
        {t("backToLogin")}
      </button>
    </form>
  );
}
