import { redirect } from "next/navigation";
import CouncilReportView, { type CouncilReport } from "@/components/reports/CouncilReportView";
import { getMe } from "@/lib/auth";
import { getDepartments } from "@/lib/departments";
import { currentAcademicYear } from "@/lib/format";
import { apiGet } from "@/lib/server";
import type { TemplateSummary } from "@/lib/types";

export default async function CouncilReportPage() {
  const me = await getMe();
  if (!me || !me.capabilities.can_monitor) redirect("/dashboard");
  const [departments, reports, templates] = await Promise.all([
    getDepartments(),
    apiGet<CouncilReport[]>("/reports/council"),
    apiGet<TemplateSummary[]>("/kpi-templates"),
  ]);
  const years = [...new Set([currentAcademicYear(), ...(templates ?? []).map((x) => x.academic_year)])].filter((y) => /^\d{4}-\d{4}$/.test(y)).sort().reverse();
  return (
    <CouncilReportView
      years={years}
      departments={departments.map(({ id, name, department_type, parent_department_id }) => ({ id, name, department_type, parent_department_id }))}
      reports={reports ?? []}
      meId={me.id}
      isAdmin={me.capabilities.is_admin}
    />
  );
}
