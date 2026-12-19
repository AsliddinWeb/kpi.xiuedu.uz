"use client";

import { IconAlertTriangle, IconCircleCheck, IconFileUpload, IconLoader2 } from "@/components/icons";
import { useTranslations } from "next-intl";
import { useState } from "react";

/** Qo'ldagi PDF tizimdagisi bilan bir xilmi: fayl brauzerda xeshlanadi, hech qayerga yuborilmaydi. */
export default function HashCheck({ expected }: { expected: string }) {
  const t = useTranslations("verify");
  const [state, setState] = useState<"idle" | "busy" | "same" | "changed">("idle");
  const [over, setOver] = useState(false);

  async function check(file: File | undefined) {
    if (!file) return;
    setState("busy");
    const digest = await crypto.subtle.digest("SHA-256", await file.arrayBuffer());
    const hex = [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
    setState(hex === expected ? "same" : "changed");
  }

  return (
    <div className="mt-5">
      <label
        onDragOver={(e) => { e.preventDefault(); setOver(true); }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => { e.preventDefault(); setOver(false); void check(e.dataTransfer.files[0]); }}
        className={`flex cursor-pointer flex-col items-center rounded border border-dashed px-4 py-5 text-center transition-colors ${over ? "border-accent bg-accent-soft" : "border-border hover:border-text-3"}`}
      >
        <input type="file" accept="application/pdf" className="sr-only" onChange={(e) => void check(e.target.files?.[0])} />
        {state === "busy" ? <IconLoader2 size={22} className="animate-spin text-text-3" /> : <IconFileUpload size={22} className="text-text-3" />}
        <span className="mt-2 text-sm font-semibold text-text-1">{t("compare")}</span>
        <span className="mt-0.5 text-xs text-text-3">{t("compareHint")}</span>
      </label>
      {state === "same" && <p className="mt-3 flex items-center gap-2 text-sm font-semibold text-success"><IconCircleCheck size={18} />{t("same")}</p>}
      {state === "changed" && <p className="mt-3 flex items-center gap-2 text-sm font-semibold text-danger"><IconAlertTriangle size={18} />{t("changed")}</p>}
      <p className="mt-3 break-all font-mono text-[10px] leading-relaxed text-text-3">SHA-256: {expected}</p>
    </div>
  );
}
