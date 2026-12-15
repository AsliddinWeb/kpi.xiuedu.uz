"use client";

import { IconCheck, IconFileDescription, IconPrinter, IconX } from "@/components/icons";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { useEffect, useState } from "react";
import ArizaView from "@/components/ariza/ArizaView";
import { useBadges, useLiveReload } from "@/components/live/LiveProvider";
import Button from "@/components/ui/Button";
import CommentDialog from "@/components/ui/CommentDialog";
import { Card, EmptyState, IconTile, PageHeader } from "@/components/ui/kit";
import Overlay from "@/components/ui/Overlay";
import Segmented from "@/components/ui/Segmented";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/client";
import { fmtDateTime, fmtScore } from "@/lib/format";
import type { Act } from "@/lib/types";
import { useIdParam } from "@/lib/useIdParam";
import { ActStatus } from "./act";

/** Xato bajarilgan amalni qaytarish aktlari: tuzgan odam izohi, administrator qarori. */
export default function ActsView({ initial, isAdmin }: { initial: Act[]; isAdmin: boolean }) {
  const t = useTranslations("acts");
  const tc = useTranslations("category");
  const ts = useTranslations("slot");
  const tst = useTranslations("status");
  const toast = useToast();
  const { pull } = useBadges();
  const [acts, setActs] = useState(initial);
  const pending = acts.filter((a) => a.status === "pending").length;
  const [filter, setFilter] = useState<"pending" | "all">(isAdmin && pending ? "pending" : "all");
  const [decision, setDecision] = useState<{ act: Act; approve: boolean } | null>(null);
  const [viewing, setViewing] = useState<number | null>(null);

  const reload = async () => setActs(await api<Act[]>("/acts").catch(() => acts));
  useLiveReload(() => void reload());

  // Kutayotganlar kelish tartibida: yangi akt pastga qo'shiladi va tugmalar odamning qo'li ostida siljimaydi.
  const waiting = acts.filter((a) => a.status === "pending").sort((a, b) => a.id - b.id);
  const shown = filter === "pending" ? waiting : [...waiting, ...acts.filter((a) => a.status !== "pending")];

  // Bildirishnoma aniq bir aktga keltirdi: u ko'rinadigan joyga suriladi va ajratib ko'rsatiladi.
  const [openId, clearOpenId] = useIdParam("act");
  const [marked, setMarked] = useState<number | null>(null);
  useEffect(() => {
    if (openId === null) return;
    setMarked(openId);
    if (!acts.some((a) => a.id === openId && a.status === "pending")) setFilter("all");
    const timer = setTimeout(() => {
      document.getElementById(`act-${openId}`)?.scrollIntoView({ block: "center", behavior: "smooth" });
      clearOpenId();
    }, 150);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- faqat havola o'zgarganda
  }, [openId]);
  return (
    <div>
      <PageHeader title={t("title")} hint={t(isAdmin ? "adminHint" : "hint")} />
      <div className="mb-4">
        <Segmented label={t("filter")} value={filter} onChange={setFilter} items={[{ value: "pending", label: t("pendingTab"), count: pending }, { value: "all", label: t("allTab") }]} />
      </div>
      {shown.length === 0 ? (
        <Card><EmptyState icon={IconFileDescription} title={t(filter === "pending" ? "emptyPending" : "empty")} /></Card>
      ) : (
        <ul className="space-y-3">
          {shown.map((act) => {
            const s = act.snapshot;
            return (
              <li key={act.id} id={`act-${act.id}`}>
                <Card className={`p-5 ${marked === act.id ? "ring-2 ring-accent" : ""}`}>
                  <div className="group flex flex-wrap items-center gap-x-3 gap-y-2">
                    <IconTile icon={IconFileDescription} color="var(--c-science)" size={44} />
                    <span className="text-base font-extrabold tracking-tight text-text-1">{act.number}</span>
                    <ActStatus status={act.status} />
                    <span className="text-xs text-text-3">{act.requested_by_name}, {fmtDateTime(act.requested_at)}</span>
                    <Link href={`/dashboard/acts/${act.id}`} className="-my-1 ml-auto flex h-10 items-center gap-1.5 rounded-sm px-2 text-sm font-medium text-text-2 hover:bg-surface-alt hover:text-text-1"><IconPrinter size={16} />{t("document")}</Link>
                  </div>
                  <div className="mt-4 grid gap-5 rounded bg-surface-alt p-4 lg:grid-cols-2">
                    <div className="text-sm">
                      <p className="text-xs font-semibold text-text-3">{t("subject")}</p>
                      <p className="mt-1 font-semibold text-text-1">{s.user_full_name}</p>
                      <p className="text-text-2">
                        {act.kind === "ariza"
                          ? `${s.category_code ? tc(String(s.category_code)) : ""}: ${s.title}`
                          : t("recommendationOf", { slot: ts(String(s.slot)) })}
                      </p>
                      <p className="mt-1 text-text-2">
                        {t("stateBefore")}: <b className="text-text-1">{[act.kind === "ariza" && tst(String(s.status)), s.awarded_score != null && t("points", { score: fmtScore(Number(s.awarded_score)) })].filter(Boolean).join(", ")}</b>
                      </p>
                      {act.ariza_id && (
                        <button type="button" onClick={() => setViewing(act.ariza_id)} className="-ml-2 mt-1 flex h-10 items-center rounded-sm px-2 text-sm font-semibold text-accent hover:bg-accent-soft">{t("openDoc")}</button>
                      )}
                    </div>
                    <div className="space-y-3 text-sm">
                      <div>
                        <p className="text-xs font-semibold text-text-3">{t("reason")}</p>
                        <p className="mt-1 whitespace-pre-wrap break-words text-text-1">{act.reason}</p>
                      </div>
                      {act.decision_comment && (
                        <div>
                          <p className="text-xs font-semibold text-text-3">{t("decision")}: {act.decided_by_name}, {fmtDateTime(act.decided_at)}</p>
                          <p className="mt-1 whitespace-pre-wrap break-words text-text-1">{act.decision_comment}</p>
                        </div>
                      )}
                    </div>
                  </div>
                  {act.can_decide && (
                    <div className="mt-4 flex gap-2 border-t border-border pt-4">
                      <Button tone="success" icon={IconCheck} onClick={() => setDecision({ act, approve: true })}>{t("approve")}</Button>
                      <Button tone="danger-ghost" icon={IconX} onClick={() => setDecision({ act, approve: false })}>{t("reject")}</Button>
                    </div>
                  )}
                </Card>
              </li>
            );
          })}
        </ul>
      )}

      {decision && (
        <CommentDialog
          title={t(decision.approve ? "approveTitle" : "rejectTitle", { number: decision.act.number ?? "" })}
          intro={
            <>
              <div className="mb-3 rounded-sm bg-surface-alt px-4 py-3">
                <p className="font-bold text-text-1">{decision.act.snapshot.user_full_name}</p>
                <p className="mt-0.5 text-text-1">{decision.act.kind === "ariza" ? decision.act.snapshot.title : t("recommendationOf", { slot: ts(String(decision.act.snapshot.slot)) })}</p>
                {decision.act.snapshot.awarded_score != null && <p className="mt-0.5">{t("points", { score: fmtScore(Number(decision.act.snapshot.awarded_score)) })}</p>}
                <p className="mt-2 break-words">{t("reason")}: {decision.act.reason}</p>
              </div>
              {t(decision.approve ? "approveHint" : "rejectHint")}
            </>
          }
          label={t("decisionComment")}
          submitLabel={t(decision.approve ? "approve" : "reject")}
          tone={decision.approve ? "success" : "danger"}
          onClose={() => setDecision(null)}
          onSubmit={async (comment) => {
            await api(`/acts/${decision.act.id}/decide`, { method: "POST", json: { approve: decision.approve, comment } });
            toast.ok(t(decision.approve ? "approvedToast" : "rejectedToast"));
            await reload();
            void pull();
          }}
        />
      )}
      {viewing && (
        <Overlay title={t("openDoc")} wide onClose={() => setViewing(null)}>
          <ArizaView id={viewing} mode="view" />
        </Overlay>
      )}
    </div>
  );
}
