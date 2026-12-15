"use client";

import { IconClipboardOff, IconInfoCircle, IconLock } from "@/components/icons";
import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import ArizaForm, { type ArizaTarget } from "@/components/ariza/ArizaForm";
import ArizaView, { clauseOf } from "@/components/ariza/ArizaView";
import { useBadges, useLiveReload } from "@/components/live/LiveProvider";
import { Card, EmptyState, IconTile, Notice } from "@/components/ui/kit";
import Overlay from "@/components/ui/Overlay";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/client";
import { fmtScore } from "@/lib/format";
import { CATEGORY_ICON, categoryColor, tone } from "@/lib/tones";
import type { Ariza, MyKpi } from "@/lib/types";
import { useIdParam } from "@/lib/useIdParam";
import IndicatorRow, { ArizaList } from "./IndicatorRow";
import ProfileCard from "./ProfileCard";
import ScoreBand from "./ScoreBand";

type Panel = { kind: "view"; id: number } | { kind: "form"; target: ArizaTarget; ariza?: Ariza };

const holding = (c: MyKpi["categories"][number], test: (a: Ariza) => boolean) => c.indicators.some((i) => i.arizalar.some(test));

export default function MyKpiView({ initial, own, openCategory }: { initial: MyKpi; own: boolean; openCategory: number | null }) {
  const t = useTranslations("kpi");
  const ta = useTranslations("ariza");
  const tc = useTranslations("category");
  const toast = useToast();
  const { pull } = useBadges();
  const [openAriza, clearOpenAriza] = useIdParam("ariza");
  const [data, setData] = useState(initial);
  const [panel, setPanel] = useState<Panel | null>(openAriza ? { kind: "view", id: openAriza } : null);
  const [selected, setSelected] = useState<number | null>(
    // Havoladagi hujjat -> so'ralgan yo'nalish -> tuzatishni kutayotgan hujjat -> birinchi yo'nalish.
    () => (initial.categories.find((c) => holding(c, (a) => a.id === openAriza)) ?? initial.categories.find((c) => c.id === openCategory) ?? initial.categories.find((c) => holding(c, (a) => a.status === "returned")) ?? initial.categories[0])?.id ?? null,
  );

  // Bildirishnomadan shu sahifaning o'ziga o'tilganda ham kerakli ariza ochilishi uchun.
  useEffect(() => {
    if (!openAriza) return;
    setPanel({ kind: "view", id: openAriza });
    const place = data.categories.find((c) => holding(c, (a) => a.id === openAriza));
    if (place) setSelected(place.id);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- faqat havola o'zgarganda
  }, [openAriza]);

  async function reload() {
    try {
      void pull();
      setData(await api<MyKpi>(`/dashboard/my-kpi${own ? "" : `?user_id=${data.profile.user_id}`}`));
    } catch (error) {
      toast.fail(error);
    }
  }
  useLiveReload(reload);

  const canSubmit = own && data.can_submit;
  const category = data.categories.find((c) => c.id === selected) ?? data.categories[0];
  const categoryRoom = category ? Math.max(0, category.max_score - category.awarded) : 0;

  function close() {
    setPanel(null);
    clearOpenAriza();
  }

  function edit(ariza: Ariza) {
    setPanel({
      kind: "form",
      ariza,
      target: {
        indicatorId: ariza.indicator_id,
        subItemId: ariza.sub_item_id,
        clause: clauseOf(ariza.indicator_number, ariza.sub_item_letter, ta),
        text: ariza.sub_item_label ?? ariza.indicator_name,
        maxScore: ariza.max_score,
        room: ariza.room,
        categoryFull: ariza.category_awarded >= ariza.category_max,
        split: ariza.split_by_authors,
        perAuthorCap: ariza.per_author_cap,
        requiresFile: data.categories.flatMap((c) => c.indicators).find((i) => i.id === ariza.indicator_id)?.requires_file ?? true,
      },
    });
  }

  return (
    <div className="space-y-5">
      <ProfileCard profile={data.profile} own={own} onSynced={reload} />

      {!category ? (
        <Card><EmptyState icon={IconClipboardOff} title={t("noTemplate")} hint={t("noTemplateHint")} /></Card>
      ) : (
        <>
          <ScoreBand data={data} selected={category.id} onSelect={setSelected} />
          {own && !data.can_submit && (
            <Notice tone="warning" icon={IconLock}>{t(data.is_restricted ? "lockedRestricted" : data.result_approved ? "lockedApproved" : "lockedDeadline")}</Notice>
          )}
          {canSubmit && data.categories.every((c) => c.indicators.every((i) => i.arizalar.length === 0)) && (
            <Notice tone="accent" icon={IconInfoCircle}><b className="block text-text-1">{t("startTitle")}</b>{t("startText")}</Notice>
          )}
          <section key={category.id} style={tone(categoryColor(category.code))} className="animate-fade-up overflow-hidden rounded-lg bg-surface shadow-soft">
            <header className="group flex flex-wrap items-center gap-x-4 gap-y-3 bg-tone/[0.06] px-5 py-5 sm:px-6">
              <IconTile icon={CATEGORY_ICON[category.code ?? "methodical"]} size={52} />
              <div className="min-w-0 flex-1 basis-60">
                <h2 className="text-lg font-bold tracking-tight text-text-1">{category.code ? tc(category.code) : category.name}</h2>
                <p className="mt-0.5 text-sm text-text-2">
                  {category.code === "leadership" ? t("leadershipHint") : categoryRoom === 0 ? t("categoryClosed") : t("categoryHint")}
                </p>
              </div>
              <p className="text-sm font-semibold text-tone">{data.result_approved ? t("categoryFinal", { score: fmtScore(category.awarded), max: fmtScore(category.max_score) }) : t("categoryRoom", { room: fmtScore(categoryRoom), max: fmtScore(category.max_score) })}</p>
            </header>
            <ul>
              {category.indicators.map((indicator) => (
                <IndicatorRow
                  key={indicator.id}
                  indicator={indicator}
                  categoryRoom={categoryRoom}
                  canSubmit={canSubmit && category.code !== "leadership"}
                  defaultOpen={category.indicators.length === 1 || indicator.arizalar.some((a) => a.id === openAriza || a.status === "returned")}
                  onAdd={(target) => setPanel({ kind: "form", target })}
                  onOpen={(id) => setPanel({ kind: "view", id })}
                />
              ))}
            </ul>
          </section>
        </>
      )}

      {data.other_arizalar.length > 0 && (
        <Card className="p-5">
          <h2 className="text-base font-bold tracking-tight text-text-1">{t("otherTitle")}</h2>
          <div className="my-3"><Notice icon={IconInfoCircle}>{t("otherHint")}</Notice></div>
          <ArizaList items={data.other_arizalar} onOpen={(id) => setPanel({ kind: "view", id })} />
        </Card>
      )}

      {panel && (
        <Overlay key={panel.kind === "view" ? panel.id : "form"} title={t(panel.kind === "view" ? "docTitle" : panel.ariza ? "fixTitle" : "newTitle")} wide onClose={close}>
          {panel.kind === "view" ? (
            <ArizaView id={panel.id} mode={own ? "own" : "view"} onChanged={reload} onGone={close} onEdit={edit} />
          ) : (
            <ArizaForm
              target={panel.target}
              ariza={panel.ariza}
              onCancel={close}
              onDone={(saved) => {
                void reload();
                setPanel({ kind: "view", id: saved.id });
              }}
            />
          )}
        </Overlay>
      )}
    </div>
  );
}
