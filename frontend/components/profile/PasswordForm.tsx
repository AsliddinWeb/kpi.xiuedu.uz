"use client";

import { IconCheck } from "@/components/icons";
import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import Button from "@/components/ui/Button";
import { Field, inputClass } from "@/components/ui/kit";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/client";

export default function PasswordForm({ onDone }: { onDone?: () => void }) {
  const t = useTranslations("profile");
  const toast = useToast();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [repeat, setRepeat] = useState("");
  const [busy, setBusy] = useState(false);

  // Yakuniy qaror serverda (app/core/security.py); bu yerda faqat yozayotganda ko'rsatib turiladi.
  const classes = [/\p{Ll}/u, /\p{Lu}/u, /\d/, /[^\p{L}\d]/u].filter((r) => r.test(next)).length;
  const rules = [
    { ok: next.length >= 12, text: t("ruleLength") },
    { ok: classes >= 3, text: t("ruleClasses") },
    { ok: next !== "" && next === repeat, text: t("ruleMatch") },
  ];

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    try {
      await api("/users/me/password", { method: "PATCH", json: { current_password: current, new_password: next } });
      setCurrent("");
      setNext("");
      setRepeat("");
      toast.ok(t("passwordChanged"));
      onDone?.();
    } catch (error) {
      toast.fail(error);
    }
    setBusy(false);
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <Field label={t("currentPassword")}>
        <input type="password" required autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} className={inputClass} />
      </Field>
      <Field label={t("newPassword")}>
        <input type="password" required autoComplete="new-password" value={next} onChange={(e) => setNext(e.target.value)} className={inputClass} />
      </Field>
      <Field label={t("confirmPassword")}>
        <input type="password" required autoComplete="new-password" value={repeat} onChange={(e) => setRepeat(e.target.value)} className={inputClass} />
      </Field>
      <ul className="space-y-1">
        {rules.map(({ ok, text }) => (
          <li key={text} className={`flex items-center gap-2 text-xs transition-colors ${ok ? "text-success" : "text-text-3"}`}>
            <IconCheck size={14} className={ok ? "" : "opacity-40"} />
            {text}
          </li>
        ))}
      </ul>
      <Button type="submit" busy={busy} disabled={!current || rules.some((r) => !r.ok)}>{t("changePassword")}</Button>
    </form>
  );
}
