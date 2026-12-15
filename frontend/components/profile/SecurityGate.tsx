"use client";

import { IconShieldLock } from "@/components/icons";
import { useTranslations } from "next-intl";
import { ToastProvider } from "@/components/ui/Toast";
import { Card } from "@/components/ui/kit";
import PasswordForm from "./PasswordForm";
import TotpSetup from "./TotpSetup";

export default function SecurityGate({ mustChangePassword }: { mustChangePassword: boolean }) {
  const t = useTranslations("profile");
  const done = () => window.location.assign("/dashboard");
  return (
    <ToastProvider>
      <main className="flex min-h-screen items-center justify-center p-4">
        <Card className="w-full max-w-md p-6">
          <IconShieldLock size={28} className="text-accent" />
          <h1 className="mt-3 text-lg font-bold text-text-1">{t(mustChangePassword ? "gatePasswordTitle" : "gateTotpTitle")}</h1>
          <p className="mb-5 mt-1 text-sm text-text-2">{t(mustChangePassword ? "gatePasswordHint" : "gateTotpHint")}</p>
          {mustChangePassword ? <PasswordForm onDone={done} /> : <TotpSetup onDone={done} />}
        </Card>
      </main>
    </ToastProvider>
  );
}
