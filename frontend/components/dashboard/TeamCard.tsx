import { useTranslations } from "next-intl";
import Link from "next/link";
import { Avatar, Card, Progress } from "@/components/ui/kit";
import type { TeamMember } from "@/lib/dashboard";
import { fmtScore } from "@/lib/format";

export default function TeamCard({ team }: { team: TeamMember[] }) {
  const t = useTranslations("home2");
  const top = Math.max(1, ...team.map((m) => m.latest_score ?? 0));
  return (
    <Card className="overflow-hidden">
      <h2 className="px-6 pb-2 pt-5 text-base font-bold tracking-tight text-text-1">{t("team")}</h2>
      <ul className="rise-list px-3 pb-3">
        {[...team].sort((a, b) => (b.latest_score ?? -1) - (a.latest_score ?? -1)).map((m, i) => (
          <li key={m.user_id} style={{ "--i": Math.min(i, 8) } as React.CSSProperties}>
            <Link href={`/dashboard/my-kpi?user=${m.user_id}`} className="flex items-center gap-3.5 rounded px-3 py-2.5 transition-colors hover:bg-surface-alt">
              <Avatar name={m.full_name} size={40} />
              <span className="min-w-0 flex-1 truncate text-sm font-semibold text-text-1">{m.full_name}</span>
              <Progress value={m.latest_score ?? 0} max={top} className="hidden h-2 w-40 sm:block" />
              <b className="w-14 text-right text-sm text-text-1">{fmtScore(m.latest_score)}</b>
            </Link>
          </li>
        ))}
      </ul>
    </Card>
  );
}
