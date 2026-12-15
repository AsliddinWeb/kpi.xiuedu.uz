import { IconCircleCheck, IconClock, IconCornerUpLeft, IconHourglass } from "@/components/icons";
import { useTranslations } from "next-intl";
import { Pill, type Tone } from "@/components/ui/kit";
import type { Ariza, ArizaStatus } from "@/lib/types";

export const STATUS_META = {
  submitted: { tone: "accent", icon: IconClock },
  returned: { tone: "danger", icon: IconCornerUpLeft },
  verified: { tone: "warning", icon: IconHourglass },
  scored: { tone: "success", icon: IconCircleCheck },
} satisfies Record<ArizaStatus, { tone: Tone; icon: typeof IconClock }>;

/** Xulosadan o'tgan hujjatning bandi maksimal ballga yetgan bo'lsa, u endi ball kutmaydi. */
export default function StatusPill({ ariza }: { ariza: Pick<Ariza, "status" | "room"> }) {
  const t = useTranslations("status");
  if (ariza.status === "verified" && ariza.room === 0) return <Pill icon={IconCircleCheck}>{t("closed")}</Pill>;
  return <Pill tone={STATUS_META[ariza.status].tone} icon={STATUS_META[ariza.status].icon}>{t(ariza.status)}</Pill>;
}
