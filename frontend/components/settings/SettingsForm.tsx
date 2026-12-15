"use client";

import { IconPhoto, IconTrash, IconUpload } from "@/components/icons";
import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { useRef, useState, type FormEvent } from "react";
import Button from "@/components/ui/Button";
import ConfirmDialog from "@/components/ui/ConfirmDialog";
import { Card, Field, inputClass } from "@/components/ui/kit";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/client";
import type { CompanySettings } from "@/lib/company";

const TYPES = "image/png,image/jpeg,image/webp";

export default function SettingsForm({ initial }: { initial: CompanySettings }) {
  const t = useTranslations("settings");
  const tu = useTranslations("ui");
  const toast = useToast();
  const router = useRouter();
  const [company, setCompany] = useState(initial);
  const [name, setName] = useState(initial.name);
  const [industry, setIndustry] = useState(initial.industry_label ?? "");
  const [busy, setBusy] = useState(false);

  async function save(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    try {
      setCompany(await api<CompanySettings>("/setup/company", { method: "PATCH", json: { name: name.trim(), industry_label: industry.trim() || null } }));
      toast.ok(t("saved"));
      router.refresh();
    } catch (error) {
      toast.fail(error);
    }
    setBusy(false);
  }

  const changed = (next: CompanySettings) => {
    setCompany(next);
    toast.ok(t("saved"));
    router.refresh();
  };

  return (
    <div className="max-w-2xl space-y-5">
      <Card className="p-5">
        <form onSubmit={save} className="space-y-4">
          <Field label={t("name")} hint={t("nameHint")}><input required maxLength={255} value={name} onChange={(e) => setName(e.target.value)} className={inputClass} /></Field>
          <Field label={t("industry")}><input value={industry} onChange={(e) => setIndustry(e.target.value)} className={inputClass} /></Field>
          <Button type="submit" busy={busy} disabled={!name.trim()}>{tu("save")}</Button>
        </form>
      </Card>
      <Picture label={t("logo")} hint={t("logoHint")} url={company.logo_url} path="/setup/company/logo" maxMb={5} contain onChange={changed} />
      <Picture label={t("coverImage")} hint={t("coverHint")} url={company.cover_image_url} path="/setup/company/cover-image" maxMb={8} onChange={changed} />
    </div>
  );
}

function Picture({ label, hint, url, path, maxMb, contain = false, onChange }: { label: string; hint: string; url: string | null; path: string; maxMb: number; contain?: boolean; onChange: (next: CompanySettings) => void }) {
  const t = useTranslations("settings");
  const toast = useToast();
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [removing, setRemoving] = useState(false);

  async function run(request: () => Promise<CompanySettings>) {
    setBusy(true);
    try {
      onChange(await request());
    } catch (error) {
      toast.fail(error);
    }
    setBusy(false);
  }

  function upload(file: File | undefined) {
    if (input.current) input.current.value = "";
    if (!file) return;
    if (!TYPES.includes(file.type) || file.size > maxMb * 1024 * 1024) {
      toast.warn(t("badPicture", { mb: maxMb }));
      return;
    }
    const form = new FormData();
    form.set("file", file);
    void run(() => api<CompanySettings>(path, { method: "POST", form }));
  }

  return (
    <Card className="flex flex-wrap items-center gap-5 p-5">
      <div className={`flex shrink-0 items-center justify-center overflow-hidden rounded-sm border border-border bg-surface-alt ${contain ? "h-20 w-20" : "h-24 w-44"}`}>
        {url ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={url} alt={label} className={contain ? "h-full w-full object-contain p-1.5" : "h-full w-full object-cover"} />
        ) : (
          <IconPhoto size={24} className="text-text-3" />
        )}
      </div>
      <div className="min-w-0 flex-1 basis-56">
        <h2 className="text-base font-bold tracking-tight text-text-1">{label}</h2>
        <p className="mb-3 mt-0.5 text-xs text-text-2">{hint}</p>
        <div className="flex flex-wrap gap-2">
          <Button size="sm" tone="outline" icon={IconUpload} busy={busy} onClick={() => input.current?.click()}>{t(url ? "logoReplace" : "logoUpload")}</Button>
          {url && <Button size="sm" tone="danger-ghost" icon={IconTrash} disabled={busy} onClick={() => setRemoving(true)}>{t("logoRemove")}</Button>}
        </div>
        <input ref={input} type="file" accept={TYPES} aria-label={label} onChange={(e) => upload(e.target.files?.[0])} className="hidden" />
      </div>
      {removing && <ConfirmDialog title={t("removeTitle", { what: label })} text={t("removeText")} label={t("logoRemove")} onClose={() => setRemoving(false)} onConfirm={async () => onChange(await api<CompanySettings>(path, { method: "DELETE" }))} />}
    </Card>
  );
}
