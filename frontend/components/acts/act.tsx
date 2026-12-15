import { useTranslations } from "next-intl";
import { Pill } from "@/components/ui/kit";
import type { Act } from "@/lib/types";

const TONE = { pending: "warning", approved: "success", rejected: "danger" } as const;

export function ActStatus({ status }: { status: Act["status"] }) {
  const t = useTranslations("acts");
  return <Pill tone={TONE[status]}>{t(`status.${status}`)}</Pill>;
}
