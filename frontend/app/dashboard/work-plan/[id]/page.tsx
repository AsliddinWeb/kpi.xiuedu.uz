import { notFound } from "next/navigation";
import PlanView from "@/components/work-plan/PlanView";
import { apiGet } from "@/lib/server";
import type { Catalog, WorkPlan } from "@/lib/workPlans";

export default async function PlanPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const [plan, catalog] = await Promise.all([/^\d+$/.test(id) ? apiGet<WorkPlan>(`/work-plans/${id}`) : null, apiGet<Catalog>("/work-plans/catalog")]);
  if (!plan || !catalog) notFound();
  return <div><PlanView key={plan.id} initial={plan} catalog={catalog} /></div>;
}
