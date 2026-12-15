"use client";

import { IconAlertTriangle, IconCheck, IconCopy, IconFileDescription, IconInfoCircle, IconLink, IconPencil, IconTrash } from "@/components/icons";
import { useTranslations } from "next-intl";
import { useCallback, useEffect, useState, type ReactNode } from "react";
import { useLiveReload } from "@/components/live/LiveProvider";
import Button from "@/components/ui/Button";
import CommentDialog from "@/components/ui/CommentDialog";
import { Avatar, Notice } from "@/components/ui/kit";
import Overlay from "@/components/ui/Overlay";
import { useToast } from "@/components/ui/Toast";
import { api, ApiError } from "@/lib/client";
import { authorShare, fmtScore } from "@/lib/format";
import type { ArizaDetail } from "@/lib/types";
import Files from "./Files";
import StatusPill from "./status";
import Timeline from "./Timeline";

export function clauseOf(number: string | null, letter: string | null, t: (key: string, values: Record<string, string>) => string): string {
  return letter ? t("clauseSub", { number: number ?? "", letter }) : t("clause", { number: number ?? "" });
}

/** Arizaning to'liq ko'rinishi. `mode` - kim ko'ryapti; amallar shunga qarab chiqadi, yakuniy tekshiruv serverda. */
export default function ArizaView({
  id,
  mode,
  onChanged,
  onEdit,
  onGone,
  action,
}: {
  id: number;
  mode: "own" | "review" | "score" | "view";
  onChanged?: () => void;
  onEdit?: (ariza: ArizaDetail) => void;
  onGone?: () => void;
  action?: (ariza: ArizaDetail, reload: () => Promise<void>) => ReactNode;
}) {
  const t = useTranslations("ariza");
  const tu = useTranslations("ui");
  const tc = useTranslations("category");
  const toast = useToast();
  const [ariza, setAriza] = useState<ArizaDetail | null>(null);
  const [failed, setFailed] = useState(false); // ochiq turganda yo'qolgan bo'lsa (qaytarib olingan), mazmuni ekranda qoladi
  const [dialog, setDialog] = useState<"act" | "withdraw" | null>(null);

  const reload = useCallback(async () => {
    try {
      setAriza(await api<ArizaDetail>(`/arizalar/${id}`));
      setFailed(false);
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) setFailed(true);
    }
  }, [id]);
  useEffect(() => {
    void reload();
  }, [reload]);
  useLiveReload(reload);

  if (failed && !ariza) return <p className="py-16 text-center text-sm text-text-2">{t("notFound")}</p>;
  if (!ariza) return <div className="space-y-3">{[24, 64, 180, 96].map((h) => <div key={h} className="skeleton" style={{ height: h }} />)}</div>;

  const canAct =
    !failed &&
    !ariza.has_pending_act &&
    ((ariza.status === "scored" && (mode === "own" || mode === "score")) ||
      (mode === "review" && (ariza.status === "verified" || ariza.status === "returned")));

  const share = authorShare(ariza.raw_score ?? 0, ariza.authors_count, ariza.split_by_authors, ariza.per_author_cap);

  async function withdraw() {
    try {
      await api(`/arizalar/${id}`, { method: "DELETE" });
      toast.ok(t("withdrawn"));
      onChanged?.();
      onGone?.();
    } catch (error) {
      toast.fail(error);
      setDialog(null);
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <div className="flex flex-wrap items-center gap-2">
          <StatusPill ariza={ariza} />
          <span className="text-xs text-text-3">{t("numberLabel", { id: ariza.id })}</span>
          {ariza.status === "scored" && (
            <span className="ml-auto text-lg font-bold text-success">{t("points", { score: fmtScore(ariza.awarded_score) })}</span>
          )}
        </div>
        <h3 className="mt-2 break-words text-lg font-bold leading-snug text-text-1">{ariza.title}</h3>
        {mode !== "own" && (
          <div className="mt-3 flex items-center gap-3">
            <Avatar name={ariza.user_full_name} src={ariza.user_image} size={38} />
            <div className="min-w-0">
              <p className="text-sm font-semibold text-text-1">{ariza.user_full_name}</p>
              <p className="text-xs text-text-2">{[ariza.user_position, ariza.user_department].filter(Boolean).join(", ")}</p>
            </div>
          </div>
        )}
      </div>

      {failed && <Notice tone="danger" icon={IconTrash}>{t("gone")}</Notice>}
      {ariza.has_pending_act && <Notice tone="warning" icon={IconFileDescription}>{t("actPending")}</Notice>}
      {ariza.duplicates.length > 0 && (
        <Notice tone="danger" icon={IconCopy}>
          <p className="font-semibold">{t("duplicateTitle")}</p>
          <ul className="mt-1 space-y-0.5">
            {ariza.duplicates.map((d) => (
              <li key={d.ariza_id}>{t("numberLabel", { id: d.ariza_id })}, {d.user_full_name}: {d.title}</li>
            ))}
          </ul>
        </Notice>
      )}

      <div className="rounded-sm bg-surface-alt px-4 py-3">
        <p className="text-xs font-semibold text-accent">{ariza.category_code ? tc(ariza.category_code) : ariza.category_name}, {clauseOf(ariza.indicator_number, ariza.sub_item_letter, t)}</p>
        <p className="mt-1 text-sm leading-relaxed text-text-1">{ariza.sub_item_label ?? ariza.indicator_name}</p>
        <p className="mt-2 text-xs text-text-2">
          {t("maxAndRoom", { max: fmtScore(ariza.max_score), room: fmtScore(ariza.room) })}
          {ariza.authors_count > 1 && `, ${t("authorsShort", { n: ariza.authors_count })}${ariza.co_authors ? `: ${ariza.co_authors}` : ""}`}
        </p>
      </div>

      <section>
        <h4 className="mb-2 text-sm font-semibold text-text-1">{t("evidence")}</h4>
        <Files ariza={ariza} openFirst={mode === "review" || mode === "score"} />
        {ariza.link_url && (
          <a href={ariza.link_url} target="_blank" rel="noopener noreferrer nofollow" className="mt-2 flex items-center gap-1.5 break-all text-sm font-medium text-accent hover:underline">
            <IconLink size={16} className="shrink-0" />
            {ariza.link_url}
          </a>
        )}
      </section>

      {ariza.status !== "scored" && ariza.room === 0 && <Notice tone={ariza.status === "verified" ? "success" : "warning"} icon={IconCheck}>{t(ariza.status === "verified" ? "roomClosed" : "roomFull")}</Notice>}
      {ariza.status === "scored" && ariza.raw_score != null && ariza.awarded_score != null && Math.abs(ariza.raw_score - ariza.awarded_score) > 0.001 && (
        <Notice tone="accent" icon={IconInfoCircle}>
          <p className="font-semibold">{t("whyTitle", { score: fmtScore(ariza.awarded_score) })}</p>
          <p className="mt-0.5">{t("whyRaw", { raw: fmtScore(ariza.raw_score) })}{share < ariza.raw_score && ` ${t("whyShare", { n: ariza.authors_count, share: fmtScore(share) })}`}{ariza.awarded_score < share && ` ${t("whyRoom", { score: fmtScore(ariza.awarded_score) })}`}</p>
        </Notice>
      )}
      {!failed && action?.(ariza, reload)}

      <section>
        <h4 className="mb-3 text-sm font-semibold text-text-1">{t("history")}</h4>
        <Timeline events={ariza.events} />
      </section>

      {(canAct || (mode === "own" && !failed && !ariza.has_pending_act && (ariza.status === "submitted" || ariza.status === "returned"))) && (
        <div className="flex flex-wrap gap-2 border-t border-border pt-4">
          {mode === "own" && ariza.status === "returned" && onEdit && <Button icon={IconPencil} onClick={() => onEdit(ariza)}>{t("fix")}</Button>}
          {mode === "own" && ariza.status !== "scored" && <Button tone="danger-ghost" icon={IconTrash} onClick={() => setDialog("withdraw")}>{t("withdraw")}</Button>}
          {canAct && <Button tone="outline" icon={IconFileDescription} onClick={() => setDialog("act")}>{t(mode === "own" ? "appeal" : "requestAct")}</Button>}
        </div>
      )}

      {dialog === "act" && (
        <CommentDialog
          title={t(mode === "own" ? "appeal" : "requestAct")}
          intro={t(mode === "own" ? "appealHint" : "actHint")}
          label={t("actReason")}
          submitLabel={t("sendAct")}
          minLength={10}
          onClose={() => setDialog(null)}
          onSubmit={async (reason) => {
            await api("/acts", { method: "POST", json: { ariza_id: ariza.id, reason } });
            toast.ok(t("actSent"));
            await reload();
            onChanged?.();
          }}
        />
      )}
      {dialog === "withdraw" && (
        <Overlay title={t("withdraw")} variant="dialog" onClose={() => setDialog(null)}>
          <p className="flex gap-2 text-sm text-text-2"><IconAlertTriangle size={18} className="shrink-0 text-danger" />{t("withdrawConfirm")}</p>
          <div className="mt-5 flex justify-end gap-2">
            <Button tone="ghost" onClick={() => setDialog(null)}>{tu("cancel")}</Button>
            <Button tone="danger" onClick={withdraw}>{t("withdraw")}</Button>
          </div>
        </Overlay>
      )}
    </div>
  );
}
