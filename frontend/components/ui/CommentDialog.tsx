"use client";

import type { Icon } from "@/components/icons";
import { useTranslations } from "next-intl";
import { useState, type FormEvent, type ReactNode } from "react";
import Button from "./Button";
import { Field, inputClass } from "./kit";
import Overlay from "./Overlay";
import { useToast } from "./Toast";

/** Har bir amal izoh bilan bajariladi: shu oynaning izohsiz tasdiqlanadigan ko'rinishi yo'q. */
export default function CommentDialog({
  title,
  label,
  placeholder,
  submitLabel,
  tone = "primary",
  icon,
  minLength = 3,
  intro,
  initial = "",
  blocked = false,
  onSubmit,
  onClose,
}: {
  title: string;
  label: string;
  placeholder?: string;
  submitLabel: string;
  tone?: "primary" | "success" | "danger";
  icon?: Icon;
  minLength?: number;
  intro?: ReactNode;
  initial?: string;
  blocked?: boolean;
  onSubmit: (comment: string) => Promise<void>;
  onClose: () => void;
}) {
  const t = useTranslations("ui");
  const toast = useToast();
  const [comment, setComment] = useState(initial);
  const [busy, setBusy] = useState(false);
  const ready = comment.trim().length >= minLength && !blocked;

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!ready || busy) return;
    setBusy(true);
    try {
      await onSubmit(comment.trim());
      onClose();
    } catch (error) {
      toast.fail(error);
      setBusy(false);
    }
  }

  return (
    <Overlay title={title} onClose={onClose} variant="dialog">
      <form onSubmit={submit} className="space-y-4">
        {intro && <div className="text-sm text-text-2">{intro}</div>}
        <Field label={label} hint={minLength > 0 ? t("minChars", { n: minLength }) : undefined}>
          <textarea data-autofocus rows={4} value={comment} onChange={(e) => setComment(e.target.value)} placeholder={placeholder} className={inputClass} />
        </Field>
        <div className="flex justify-end gap-2">
          <Button tone="ghost" onClick={onClose}>{t("cancel")}</Button>
          <Button type="submit" tone={tone} icon={icon} busy={busy} disabled={!ready}>{submitLabel}</Button>
        </div>
      </form>
    </Overlay>
  );
}
