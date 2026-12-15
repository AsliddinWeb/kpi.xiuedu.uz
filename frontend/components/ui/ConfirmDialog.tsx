"use client";

import { useTranslations } from "next-intl";
import { useState, type ReactNode } from "react";
import Button from "./Button";
import Overlay from "./Overlay";
import { useToast } from "./Toast";

export default function ConfirmDialog({ title, text, label, tone = "danger", onConfirm, onClose }: { title: string; text: ReactNode; label: string; tone?: "danger" | "success"; onConfirm: () => Promise<unknown>; onClose: () => void }) {
  const t = useTranslations("ui");
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  return (
    <Overlay title={title} variant="dialog" onClose={onClose}>
      <div className="text-sm leading-relaxed text-text-2">{text}</div>
      <div className="mt-5 flex justify-end gap-2">
        <Button tone="ghost" onClick={onClose}>{t("cancel")}</Button>
        <Button
          tone={tone}
          busy={busy}
          onClick={async () => {
            setBusy(true);
            try {
              await onConfirm();
              onClose();
            } catch (error) {
              toast.fail(error);
              setBusy(false);
            }
          }}
        >
          {label}
        </Button>
      </div>
    </Overlay>
  );
}
