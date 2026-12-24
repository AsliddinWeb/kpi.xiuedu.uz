"use client";

import { IconCloudUpload, IconFile, IconInfoCircle, IconX } from "@/components/icons";
import { useTranslations } from "next-intl";
import { useRef, useState, type FormEvent } from "react";
import Button from "@/components/ui/Button";
import { Field, inputClass, Notice } from "@/components/ui/kit";
import { useToast } from "@/components/ui/Toast";
import { api, ApiError } from "@/lib/client";
import { copyToMemory } from "@/lib/files";
import { authorShare, fmtScore, fmtSize } from "@/lib/format";
import type { Ariza } from "@/lib/types";

const ACCEPT = ".pdf,.jpg,.jpeg,.png,.webp,.docx,.xlsx,.pptx";
const MAX_FILES = 10;
const MAX_BYTES = 20 * 1024 * 1024;

export type ArizaTarget = {
  indicatorId: number;
  subItemId: number | null;
  clause: string;
  text: string;
  maxScore: number;
  room: number;
  categoryFull: boolean;
  split: boolean;
  perAuthorCap: number | null;
  requiresFile: boolean;
  /** Bandga nima yuklash mumkinligi haqida tavsiya (alohida ballanmaydi) */
  hints?: string[];
};

const Star = () => <span className="text-danger" aria-hidden> *</span>;

export default function ArizaForm({ target, ariza, onDone, onCancel }: { target: ArizaTarget; ariza?: Ariza; onDone: (ariza: Ariza) => void; onCancel: () => void }) {
  const t = useTranslations("ariza");
  const tu = useTranslations("ui");
  const toast = useToast();
  const picker = useRef<HTMLInputElement>(null);
  const [title, setTitle] = useState(ariza?.title ?? "");
  const [comment, setComment] = useState("");
  const [link, setLink] = useState(ariza?.link_url ?? "");
  const [authors, setAuthors] = useState(String(ariza?.authors_count ?? 1));
  const [coAuthors, setCoAuthors] = useState(ariza?.co_authors ?? "");
  const [kept, setKept] = useState(ariza?.files ?? []);
  const [files, setFiles] = useState<File[]>([]);
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const [reading, setReading] = useState(false);
  const [progress, setProgress] = useState<number | null>(null);

  const authorsOk = !target.split || (/^\d+$/.test(authors.trim()) && Number(authors) >= 1 && Number(authors) <= 50);
  const authorsCount = authorsOk && target.split ? Number(authors) : 1;
  const url = link.trim() && !/^[a-z][a-z0-9+.-]*:/i.test(link.trim()) ? `https://${link.trim()}` : link.trim(); // "doi.org/..." ham bo'ladi
  const linkOk = !url || (/^https?:\/\/[^\s/]+\.[^\s]+$/i.test(url) && URL.canParse(url));
  const share = authorShare(target.maxScore, authorsCount, target.split, target.perAuthorCap);
  const hasFile = kept.length + files.length > 0;
  const missing = [
    title.trim().length < 3 && t("title"),
    !authorsOk && t("authorsCount"),
    target.requiresFile && !hasFile && t("files"),
    !linkOk && t("link"),
    comment.trim().length < 3 && t(ariza ? "fixComment" : "comment"),
  ].filter(Boolean);
  const ready = missing.length === 0;

  async function add(list: FileList | null) {
    if (!list?.length) return;
    const chosen = [...list];
    if (picker.current) picker.current.value = "";
    setReading(true);
    const next = [...files];
    const left: string[] = [];
    const unreadable: string[] = [];
    for (const original of chosen) {
      // Fayl darhol xotiraga olinadi: keyin asl fayl o'chsa yoki o'zgarsa ham yuborish buzilmaydi.
      const file = ACCEPT.split(",").some((ext) => original.name.toLowerCase().endsWith(ext)) && original.size <= MAX_BYTES ? await copyToMemory(original) : original;
      if (!file) {
        unreadable.push(original.name);
        continue;
      }
      if (!ACCEPT.split(",").some((ext) => file.name.toLowerCase().endsWith(ext))) toast.warn(t("badType", { name: file.name }));
      else if (file.size > MAX_BYTES) toast.warn(t("tooLarge", { name: file.name }));
      else if ([...next.map((f) => ({ name: f.name, size: f.size })), ...kept.map((f) => ({ name: f.original_filename, size: f.size_bytes }))].some((f) => f.name === file.name && f.size === file.size)) toast.warn(t("sameFile", { name: file.name }));
      else if (next.length + kept.length >= MAX_FILES) left.push(file.name);
      else next.push(file);
    }
    if (left.length) toast.warn(t("overLimit", { max: MAX_FILES, n: left.length, names: left.slice(0, 3).join(", ") + (left.length > 3 ? "…" : "") }));
    if (unreadable.length) toast.warn(tu("fileUnreadable", { name: unreadable.slice(0, 3).join(", ") + (unreadable.length > 3 ? "…" : "") }));
    setFiles(next);
    setReading(false);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!ready || busy || reading) return;
    setBusy(true);
    const form = new FormData();
    if (!ariza) {
      form.set("indicator_id", String(target.indicatorId));
      if (target.subItemId) form.set("sub_item_id", String(target.subItemId));
    }
    form.set("title", title.trim());
    form.set("employee_comment", comment.trim());
    if (url) form.set("link_url", url);
    form.set("authors_count", String(target.split ? authorsCount : 1));
    if (target.split && authorsCount > 1) form.set("co_authors", coAuthors.trim());
    for (const file of files) form.append("files", file);
    for (const file of ariza?.files ?? []) if (!kept.includes(file)) form.append("remove_file_ids", String(file.id));
    try {
      const saved = await api<Ariza>(ariza ? `/arizalar/${ariza.id}/resubmit` : "/arizalar", {
        method: "POST",
        form,
        onProgress: files.length ? setProgress : undefined,
      });
      toast.ok(t(ariza ? "resubmitted" : "submitted"));
      onDone(saved);
    } catch (error) {
      toast.fail(error instanceof ApiError && error.status === 0 && files.length ? new ApiError(tu("uploadFailed"), 0) : error);
      setBusy(false);
      setProgress(null);
    }
  }

  return (
    <form onSubmit={submit} noValidate className="space-y-5">
      <div className="rounded-sm bg-surface-alt px-4 py-3">
        <p className="text-xs font-semibold text-accent">{target.clause}</p>
        <p className="mt-1 text-sm leading-relaxed text-text-1">{target.text}</p>
        {!!target.hints?.length && (
          <div className="mt-2.5">
            <p className="text-xs font-semibold text-text-2">{t("hintsTitle")}</p>
            <ul className="mt-1 space-y-0.5 text-xs leading-relaxed text-text-2">{target.hints.map((h) => <li key={h}>{h}</li>)}</ul>
          </div>
        )}
        <p className="mt-2 text-xs text-text-2">{t("maxAndRoom", { max: fmtScore(target.maxScore), room: fmtScore(target.room) })}</p>
      </div>
      {target.room === 0 && <Notice tone="warning" icon={IconInfoCircle}>{t(target.categoryFull ? "closedHintCategory" : "closedHint")}</Notice>}
      {ariza?.reviewer_comment && <Notice tone="danger" icon={IconInfoCircle}><b>{t("returnReason")}</b> {ariza.reviewer_comment}</Notice>}
      {ariza && <p className="text-xs text-text-2">{t("otherClause")}</p>}

      <Field label={<>{t("title")}<Star /></>} hint={t("titleHint")}>
        <input data-autofocus required maxLength={500} value={title} onChange={(e) => setTitle(e.target.value)} className={inputClass} />
      </Field>

      {target.split && (
        <div className="grid gap-4 sm:grid-cols-[9rem_1fr]">
          <Field label={<>{t("authorsCount")}<Star /></>} error={authorsOk ? null : t("authorsRange")}>
            <input inputMode="numeric" value={authors} onChange={(e) => setAuthors(e.target.value)} className={inputClass} />
          </Field>
          {authorsCount > 1 && (
            <Field label={t("coAuthors")}>
              <input maxLength={1000} value={coAuthors} onChange={(e) => setCoAuthors(e.target.value)} placeholder={t("coAuthorsPlaceholder")} className={inputClass} />
            </Field>
          )}
          <p className="text-xs text-text-2 sm:col-span-2">
            {authorsCount > 1 ? t("shareHint", { n: authorsCount, share: fmtScore(share) }) : t("splitHint")}
          </p>
        </div>
      )}

      <div>
        <p className="mb-1.5 text-[13px] font-medium text-text-2">{t("files")}{target.requiresFile && <Star />}</p>
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            add(e.dataTransfer.files);
          }}
          className={`rounded-sm border-2 border-dashed transition-colors ${dragging ? "border-accent bg-accent-soft" : "border-border hover:border-text-3"}`}
        >
          <button type="button" onClick={() => picker.current?.click()} className="flex w-full flex-col items-center gap-1 px-4 py-6 text-center outline-none focus-visible:ring-2 focus-visible:ring-accent">
            <IconCloudUpload size={26} className="text-accent" />
            <span className="text-sm font-semibold text-text-1">{t("dropFiles")}</span>
            <span className="text-xs text-text-3">{t("fileRules")}</span>
          </button>
          <input ref={picker} type="file" multiple accept={ACCEPT} onChange={(e) => add(e.target.files)} className="hidden" aria-label={t("files")} />
        </div>
        {hasFile && (
          <ul className="mt-2 space-y-1.5">
            {[...kept.map((f) => ({ key: `k${f.id}`, name: f.original_filename, size: f.size_bytes, remove: () => setKept(kept.filter((x) => x !== f)) })),
              ...files.map((f) => ({ key: `n${f.name}${f.size}`, name: f.name, size: f.size, remove: () => setFiles(files.filter((x) => x !== f)) }))].map((f) => (
              <li key={f.key} className="flex animate-fade-up items-center gap-2 rounded-sm border border-border px-3 py-2 text-sm">
                <IconFile size={17} className="shrink-0 text-text-3" />
                <span className="min-w-0 flex-1 truncate">{f.name}</span>
                <span className="text-xs text-text-3">{fmtSize(f.size)}</span>
                <button type="button" onClick={f.remove} aria-label={t("removeFile", { name: f.name })} className="-my-2 -mr-2 flex h-10 w-10 items-center justify-center rounded-sm text-text-3 hover:bg-danger-soft hover:text-danger"><IconX size={16} /></button>
              </li>
            ))}
          </ul>
        )}
      </div>

      <Field label={t("link")} hint={t("linkHint")} error={linkOk ? null : t("linkBad")}>
        <input inputMode="url" maxLength={1000} value={link} onChange={(e) => setLink(e.target.value)} placeholder="https://" className={inputClass} />
      </Field>
      <Field label={<>{ariza ? t("fixComment") : t("comment")}<Star /></>} hint={tu("minChars", { n: 3 })}>
        <textarea required rows={3} maxLength={4000} value={comment} onChange={(e) => setComment(e.target.value)} placeholder={ariza ? t("fixCommentPlaceholder") : t("commentPlaceholder")} className={inputClass} />
      </Field>

      <div className="sticky -bottom-6 -mx-6 -mb-6 flex flex-wrap items-center justify-end gap-2 border-t border-border bg-surface px-6 py-4">
        {missing.length > 0 && <p aria-live="polite" className="mr-auto basis-full text-[13px] text-text-2 sm:basis-0 sm:flex-1">{t("missing", { list: missing.join(", ") })}</p>}
        {progress !== null && busy && (
          <div role="progressbar" aria-label={tu("uploading")} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(progress * 100)} className="flex min-w-36 items-center gap-2 text-xs text-text-2">
            <span className="h-1.5 flex-1 overflow-hidden rounded-full bg-surface-alt"><span className="block h-full rounded-full bg-accent transition-[width] duration-200" style={{ width: `${Math.round(progress * 100)}%` }} /></span>
            <span className="tabular-nums">{progress < 1 ? `${Math.round(progress * 100)}%` : tu("processing")}</span>
          </div>
        )}
        <Button tone="ghost" onClick={onCancel} disabled={busy}>{tu("cancel")}</Button>
        <Button type="submit" busy={busy || reading} disabled={!ready}>{t(ariza ? "resubmit" : "submit")}</Button>
      </div>
    </form>
  );
}
