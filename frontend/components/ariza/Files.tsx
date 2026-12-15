"use client";

import { IconDownload, IconExternalLink, IconFile, IconFileTypePdf, IconPhoto } from "@/components/icons";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { fmtSize } from "@/lib/format";
import type { Ariza, ArizaFile } from "@/lib/types";

const previewable = (file: ArizaFile) => file.content_type === "application/pdf" || !!file.content_type?.startsWith("image/");

/** Dalil hujjatlari shu yerning o'zida ochiladi: mas'ul har bir faylni yuklab olishi shart emas. */
export default function Files({ ariza, openFirst = false }: { ariza: Ariza; openFirst?: boolean }) {
  const t = useTranslations("ariza");
  const [openId, setOpenId] = useState<number | null>(openFirst ? (ariza.files.find(previewable)?.id ?? null) : null);
  const open = ariza.files.find((f) => f.id === openId);
  const url = (file: ArizaFile) => `/api/v1/arizalar/${ariza.id}/files/${file.id}`;

  if (!ariza.files.length) return <p className="text-sm text-text-3">{t("noFiles")}</p>;

  return (
    <div className="space-y-2">
      <ul className="flex flex-wrap gap-2">
        {ariza.files.map((file) => {
          const FileIcon = file.content_type === "application/pdf" ? IconFileTypePdf : file.content_type?.startsWith("image/") ? IconPhoto : IconFile;
          const active = file.id === openId;
          return (
            <li key={file.id} className={`flex max-w-full items-stretch overflow-hidden rounded-sm border text-sm transition-colors ${active ? "border-accent bg-accent-soft" : "border-border bg-surface"}`}>
              {previewable(file) ? (
                <button type="button" aria-pressed={active} onClick={() => setOpenId(active ? null : file.id)} className="flex min-w-0 items-center gap-2 px-3 py-2 text-left hover:text-accent">
                  <FileIcon size={18} className="shrink-0 text-accent" />
                  <span className="truncate font-medium">{file.original_filename}</span>
                  <span className="shrink-0 text-xs text-text-3">{fmtSize(file.size_bytes)}</span>
                </button>
              ) : (
                <span className="flex min-w-0 items-center gap-2 px-3 py-2">
                  <FileIcon size={18} className="shrink-0 text-text-3" />
                  <span className="truncate font-medium">{file.original_filename}</span>
                  <span className="shrink-0 text-xs text-text-3">{fmtSize(file.size_bytes)}</span>
                </span>
              )}
              <a href={url(file)} aria-label={t("download", { name: file.original_filename })} title={t("download", { name: file.original_filename })} className="flex w-9 items-center justify-center border-l border-border text-text-3 hover:bg-surface-alt hover:text-text-1">
                <IconDownload size={16} />
              </a>
            </li>
          );
        })}
      </ul>
      {open && (
        <div className="relative animate-dialog overflow-hidden rounded-sm border border-border bg-surface-alt">
          {open.content_type === "application/pdf" ? (
            <iframe key={open.id} src={`${url(open)}?inline=true#view=FitH`} title={open.original_filename} className="h-[60vh] w-full" />
          ) : (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={`${url(open)}?inline=true`} alt={open.original_filename} className="mx-auto max-h-[60vh] object-contain" />
          )}
          <a href={`${url(open)}?inline=true`} target="_blank" rel="noopener" className="absolute bottom-2 right-2 flex items-center gap-1.5 rounded-sm border border-border bg-surface px-2.5 py-1.5 text-xs font-semibold text-text-2 shadow-sm hover:text-text-1">
            <IconExternalLink size={14} />
            {t("openTab")}
          </a>
        </div>
      )}
    </div>
  );
}
