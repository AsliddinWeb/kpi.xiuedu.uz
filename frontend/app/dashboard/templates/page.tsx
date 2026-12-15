import TemplatesView from "@/components/nizom/TemplatesView";
import { getMe } from "@/lib/auth";
import { getEmployees } from "@/lib/employees";
import { apiGet } from "@/lib/server";
import type { PositionNorm, Responsible, Template, TemplateSummary } from "@/lib/types";

/** Ball qo'yadigan, tasdiqlaydigan va rektor yo'nalish mas'uli bo'lmaydi (backend ham rad etadi). */
const NOT_RESPONSIBLE = new Set(["super_admin", "admin", "quality_control", "rector"]);

export default async function TemplatesPage() {
  const [me, list] = await Promise.all([getMe(), apiGet<TemplateSummary[]>("/kpi-templates")]);
  const caps = me?.capabilities;
  const all = list ?? [];
  const current = all.filter((x) => x.is_active && x.track);
  const [templates, responsibles, norms, people] = await Promise.all([
    Promise.all(current.map((x) => apiGet<Template>(`/kpi-templates/${x.id}`))),
    caps?.can_monitor ? apiGet<Responsible[]>("/responsibles") : null,
    caps?.can_monitor ? apiGet<PositionNorm[]>("/positions/norms") : null,
    caps?.is_admin ? getEmployees() : [],
  ]);
  return (
    <TemplatesView
      templates={templates.filter((x): x is Template => x !== null)}
      archive={caps?.can_monitor ? all.filter((x) => !current.includes(x)) : []}
      ownTrack={me?.kpi_track ?? null}
      isAdmin={!!caps?.is_admin}
      responsibles={responsibles}
      norms={norms}
      people={people.filter((p) => p.is_active && !NOT_RESPONSIBLE.has(p.role)).map((p) => ({ id: p.id, full_name: p.full_name, role: p.role, department: p.hemis_department_name }))}
    />
  );
}
