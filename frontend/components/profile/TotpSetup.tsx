"use client";

import { useTranslations } from "next-intl";
import { toDataURL } from "qrcode";
import { useEffect, useState, type FormEvent } from "react";
import Button from "@/components/ui/Button";
import CodeInput from "@/components/ui/CodeInput";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/client";

export default function TotpSetup({ onDone }: { onDone: () => void }) {
  const t = useTranslations("profile");
  const toast = useToast();
  const [setup, setSetup] = useState<{ secret: string; qr: string } | null>(null);
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let alive = true;
    // QR brauzerning o'zida chiziladi: maxfiy kalit hech qanday tashqi servisga yuborilmaydi.
    api<{ secret: string; uri: string }>("/auth/totp/setup", { method: "POST" })
      .then(async ({ secret, uri }) => alive && setSetup({ secret, qr: await toDataURL(uri, { margin: 1, width: 200 }) }))
      .catch((error) => alive && toast.fail(error));
    return () => {
      alive = false;
    };
  }, [toast]);

  async function enable(value: string) {
    if (busy || value.length !== 6) return;
    setBusy(true);
    try {
      await api("/auth/totp/enable", { method: "POST", json: { code: value } });
      toast.ok(t("totpEnabled"));
      onDone();
    } catch (error) {
      toast.fail(error);
      setCode("");
      setBusy(false);
    }
  }

  return (
    <form
      onSubmit={(e: FormEvent) => {
        e.preventDefault();
        void enable(code);
      }}
      className="space-y-4"
    >
      <ol className="list-decimal space-y-1 pl-5 text-sm text-text-2">
        <li>{t("totpStep1")}</li>
        <li>{t("totpStep2")}</li>
        <li>{t("totpStep3")}</li>
      </ol>
      <div className="flex flex-col items-center gap-2">
        {setup ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={setup.qr} alt={t("totpQr")} width={200} height={200} className="rounded-sm border border-border bg-white" />
        ) : (
          <div className="skeleton h-[200px] w-[200px]" />
        )}
        {setup && <code className="select-all break-all text-center text-xs text-text-2">{setup.secret.match(/.{1,4}/g)?.join(" ")}</code>}
      </div>
      <CodeInput value={code} onChange={setCode} onComplete={enable} label={t("totpCode")} />
      <Button type="submit" busy={busy} disabled={!setup || code.length !== 6} className="w-full">{t("totpEnable")}</Button>
    </form>
  );
}
