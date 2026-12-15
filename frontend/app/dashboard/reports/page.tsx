import { redirect } from "next/navigation";
import { isOversight } from "@/components/dashboard/nav-items";
import ReportsView, { type BonusRow, type BonusStatus, type ResultRow } from "@/components/reports/ReportsView";
import { getMe } from "@/lib/auth";
import { getDepartmentComparison } from "@/lib/dashboard";
import { getDepartments } from "@/lib/departments";
import { getEmployees } from "@/lib/employees";
import { getExports } from "@/lib/exports";
import { currentAcademicYear, tashkentToday } from "@/lib/format";
import { apiGet } from "@/lib/server";
import type { LeaderSlot, TemplateSummary } from "@/lib/types";

type Result = { id: number; user_id: number; total_score: number; status: "computed" | "approved"; approval_comment: string | null; unfinished: number; missing_leaders: LeaderSlot[] };

export default async function ReportsPage({ searchParams }: { searchParams: Promise<{ period?: string }> }) {
  const [me, { period: asked }] = await Promise.all([getMe(), searchParams]);
  if (!me || !isOversight({ role: me.role, caps: me.capabilities })) redirect("/dashboard");
  const period = /^\d{4}-\d{4}$/.test(asked ?? "") ? asked! : currentAcademicYear();
  const [results, people, departments, comparison, bonuses, bonusStatus, exportsList, templates, deadline] = await Promise.all([
    apiGet<Result[]>(`/kpi-results?period=${period}`),
    getEmployees(),
    getDepartments(),
    getDepartmentComparison(period),
    apiGet<BonusRow[]>(`/bonuses?period=${period}`),
    apiGet<BonusStatus>(`/bonuses/status?period=${period}`),
    getExports(),
    apiGet<TemplateSummary[]>("/kpi-templates"),
    apiGet<{ recommendation_from: string }>(`/force-majeure/deadlines/${period}`),
  ]);
  const person = new Map(people.map((p) => [p.id, p]));
  const department = new Map(departments.map((d) => [d.id, d.name]));
  const rows: ResultRow[] = (results ?? [])
    // Ishdan ketgan xodim faqat natijasi tasdiqlangan bo'lsa ko'rinadi (ustama hisobida qoladi).
    .filter((r) => (person.get(r.user_id)?.is_active || r.status === "approved") && (person.get(r.user_id)?.is_teacher || r.total_score > 0))
    .map((r) => {
      const p = person.get(r.user_id);
      return { ...r, full_name: p?.full_name ?? `#${r.user_id}`, department: (p?.department_id && department.get(p.department_id)) || null };
    })
    .sort((a, b) => b.total_score - a.total_score);
  const years = [...new Set([currentAcademicYear(), ...(templates ?? []).map((x) => x.academic_year)])].filter((y) => /^\d{4}-\d{4}$/.test(y)).sort().reverse();
  const from = deadline?.recommendation_from ?? null;
  const approvalFrom = from && from > tashkentToday() ? from : null;
  return (
    <ReportsView key={period} period={period} years={years} isAdmin={me.capabilities.is_admin} approvalFrom={approvalFrom} results={rows} departments={comparison} bonuses={bonuses ?? []} bonusStatus={bonusStatus} exports={exportsList} />
  );
}
