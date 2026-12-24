"use client";

import { useTranslations } from "next-intl";
import { IconFileUpload } from "@/components/icons";
import { useToast } from "@/components/ui/Toast";
import { copyToMemory } from "@/lib/files";

/** Bitta fayl tanlash. Brauzerning o'z tugmasi har doim brauzer tilida chiqadi, shuning uchun matn bizniki. */
export default function FilePicker({ label, accept, file, onPick }: { label: string; accept: string; file: File | null; onPick: (file: File | null) => void }) {
  const t = useTranslations("ui");
  const toast = useToast();

  async function pick(input: HTMLInputElement) {
    const chosen = input.files?.[0];
    input.value = "";
    if (!chosen) return;
    const copy = await copyToMemory(chosen);
    if (!copy) toast.warn(t("fileUnreadable", { name: chosen.name }));
    onPick(copy);
  }
  return (
    <span className="relative flex items-center gap-3 rounded-sm border border-dashed border-text-3/50 px-4 py-3 text-sm transition-colors focus-within:ring-2 focus-within:ring-accent hover:bg-surface-alt">
      <IconFileUpload size={20} className="shrink-0 text-accent" />
      <span className={`min-w-0 flex-1 truncate ${file ? "font-medium text-text-1" : "text-text-2"}`}>{file ? file.name : t("noFile")}</span>
      <span className="shrink-0 font-semibold text-accent">{t(file ? "changeFile" : "browse")}</span>
      <input aria-label={label} type="file" accept={accept} onChange={(e) => pick(e.currentTarget)} className="absolute inset-0 cursor-pointer opacity-0" />
    </span>
  );
}
