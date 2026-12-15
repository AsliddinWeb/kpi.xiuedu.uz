import { useTranslations } from "next-intl";
import { fmtDateTime, fmtScore } from "@/lib/format";
import type { ArizaEvent } from "@/lib/types";

const DOT: Record<string, string> = {
  returned: "bg-danger",
  act_requested: "bg-warning",
  act_rejected: "bg-danger",
  act_approved: "bg-warning",
  verified: "bg-success",
  scored: "bg-success",
};

export default function Timeline({ events }: { events: ArizaEvent[] }) {
  const t = useTranslations("event");
  return (
    <ol className="relative space-y-4 before:absolute before:bottom-2 before:left-[5px] before:top-2 before:w-px before:bg-border">
      {events.map((event, i) => (
        <li key={i} className="relative pl-6">
          <span className={`absolute left-0 top-[5px] h-[11px] w-[11px] rounded-full ring-4 ring-surface ${DOT[event.action] ?? "bg-accent"}`} />
          <p className="text-sm text-text-1">
            <span className="font-semibold">{t(event.action)}</span>
            {event.score != null && <span className="font-semibold text-success">, {t("points", { score: fmtScore(event.score) })}</span>}
          </p>
          <p className="text-xs text-text-3">{event.actor_name}, {fmtDateTime(event.created_at)}</p>
          {event.comment && <p className="mt-1 whitespace-pre-wrap break-words rounded-sm bg-surface-alt px-3 py-2 text-sm text-text-2">{event.comment}</p>}
        </li>
      ))}
    </ol>
  );
}
