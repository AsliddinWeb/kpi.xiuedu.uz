"use client";

import { IconAlertTriangle, IconBook, IconChevronDown, IconRefresh } from "@/components/icons";
import { useTranslations } from "next-intl";
import { useState } from "react";
import Button from "@/components/ui/Button";
import { Avatar, Card, Pill } from "@/components/ui/kit";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/client";
import { fmtDateTime } from "@/lib/format";
import type { TeacherProfile } from "@/lib/types";

/** HEMIS'dan kelgan shaxsiy ma'lumot, lavozimlar va o'tadigan fanlar. Har kirishda avtomatik yangilanadi. */
export default function ProfileCard({ profile, own, onSynced }: { profile: TeacherProfile; own: boolean; onSynced: () => Promise<void> }) {
  const t = useTranslations("kpi");
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState(false);

  async function sync() {
    setBusy(true);
    try {
      await api(own ? "/users/me/hemis-sync" : `/users/${profile.user_id}/hemis-sync`, { method: "POST" });
      await onSynced();
      toast.ok(t("synced"));
    } catch (error) {
      toast.fail(error);
    }
    setBusy(false);
  }

  const facts = [profile.position_title, profile.department_name].filter(Boolean).join(", ");
  const degree = [profile.academic_degree_name, profile.academic_rank_name].filter(Boolean).join(", ");
  return (
    <Card>
      <div className="flex flex-wrap items-center gap-5 p-5 sm:p-6">
        <Avatar name={profile.full_name} src={profile.image_url} size={72} />
        <div className="min-w-0 flex-1 basis-64">
          <h1 className="text-xl font-extrabold leading-tight tracking-[-0.03em] text-text-1 lg:text-2xl">{profile.full_name}</h1>
          <p className="mt-0.5 text-sm text-text-2">{facts || t("noPosition")}</p>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            {profile.track && <Pill tone="accent">{t(`trackBadge.${profile.track}`)}</Pill>}
            {degree && <span className="text-xs text-text-2">{degree}</span>}
          </div>
        </div>
        <div className="flex flex-col items-start gap-1 sm:items-end">
          {profile.hemis_linked && <Button tone="outline" size="sm" icon={IconRefresh} busy={busy} onClick={sync}>{t("syncNow")}</Button>}
          <p className="text-xs text-text-3">
            {profile.hemis_linked ? (profile.synced_at ? t("syncedAt", { time: fmtDateTime(profile.synced_at) }) : t("notSyncedYet")) : t("notLinked")}
          </p>
        </div>
      </div>

      {(profile.sync_error || profile.degree_conflict) && (
        <div className="flex items-start gap-2 border-t border-border bg-warning-soft px-5 py-3 text-sm text-text-1">
          <IconAlertTriangle size={17} className="mt-0.5 shrink-0 text-warning" />
          <div>
            {profile.degree_conflict && <p>{t("degreeConflict")}</p>}
            {profile.sync_error && <p>{t("syncError", { error: profile.sync_error })}</p>}
          </div>
        </div>
      )}

      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        className="group flex w-full items-center justify-between rounded-b-lg border-t border-border px-5 py-3.5 text-sm font-semibold sm:px-6 text-text-1 transition-colors hover:bg-surface-alt"
      >
        <span className="flex items-center gap-2.5">
          <IconBook size={20} className="text-accent" />{t("subjects")}
          <span className="rounded-full bg-accent-soft px-2 py-0.5 text-xs font-bold text-accent">{profile.subjects.length}</span>
        </span>
        <IconChevronDown size={17} className={`text-text-3 transition-transform ${open ? "rotate-180" : ""}`} />
      </button>
      <div className="reveal" data-open={open}>
        <div>
          <div className="grid gap-x-8 gap-y-5 border-t border-border px-5 py-4 lg:grid-cols-[2fr_1fr]">
            {profile.subjects.length === 0 ? (
              <p className="text-sm text-text-2">{t("noSubjects")}</p>
            ) : (
              <ul className="divide-y divide-border">
                {profile.subjects.map((s, i) => (
                  <li key={i} className="py-2.5 first:pt-0 last:pb-0">
                    <p className="text-sm font-medium text-text-1">{s.name}</p>
                    <p className="mt-0.5 text-xs text-text-2">{[s.semester, s.training_types.join(", "), s.groups.join(", ")].filter(Boolean).join(", ")}</p>
                  </li>
                ))}
              </ul>
            )}
            {profile.positions.length > 0 && (
              <div>
                <p className="mb-2 text-xs font-semibold text-text-2">{t("positions")}</p>
                <ul className="space-y-2">
                  {profile.positions.map((p, i) => (
                    <li key={i} className="text-sm text-text-1">
                      {p.position}
                      <span className="block text-xs text-text-3">{[p.department, p.form, p.rate].filter(Boolean).join(", ")}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </div>
      </div>
    </Card>
  );
}
