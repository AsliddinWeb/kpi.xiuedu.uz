export type SectionCode = "teaching" | "methodical" | "research" | "mentoring" | "development";
export type PlanStatus = "draft" | "submitted" | "agreed" | "approved" | "returned" | "reported" | "closed";
export type Verdict = "done" | "partial" | "not_done";

export type KpiTarget = {
  key: string;
  category_code: string;
  number: string;
  letter: string | null;
  label: string;
  max_score: number;
};
export type WorkType = {
  key: string;
  section: SectionCode;
  number: string;
  name: string;
  unit: string;
  evidence: string;
  hours: number | null;
  max_quantity: number | null;
  kpi: string[];
};
export type Catalog = { work_types: WorkType[]; kpi_targets: KpiTarget[]; recommended_teaching_hours: number };

export type PlanItem = {
  id: number;
  section: SectionCode;
  work_type: string;
  number: string | null;
  work_name: string | null;
  unit: string;
  evidence: string | null;
  title: string;
  semester: 0 | 1 | 2;
  quantity: number;
  unit_hours: number | null;
  hours: number | null;
  due_date: string | null;
  kpi: KpiTarget | null;
  planned_score: number | null;
  state: "active" | "proposed" | "rejected";
  added_later: boolean;
  done: number;
  done_auto: boolean;
  done_quantity: number;
  done_note: string | null;
  /** Qo'shimcha ish nega rad etilgani. */
  decision_note: string | null;
  percent: number;
};
export type PlanSection = { code: SectionCode; items: number; percent: number; hours: number; hours_by_semester: [number, number, number] };
export type PlanEvent = { action: string; actor_name: string; actor_role: string; comment: string | null; semester: 1 | 2 | null; verdict: Verdict | null; created_at: string };

export type WorkPlan = {
  id: number;
  user_id: number;
  user_full_name: string;
  position: string | null;
  department: string | null;
  degree: string | null;
  rank: string | null;
  picture_url: string | null;
  employment: { position: string | null; department: string | null; form: string | null; rate: string | null }[];
  head_name: string | null;
  approver_role: string;
  minimal_score: number | null;
  period: string;
  status: PlanStatus;
  created_at: string;
  hemis_hours_at: string | null;
  /** HEMIS'da o'tilgan, lekin rejada yo'q fanlar. */
  hemis_unmatched: string[];
  report_from: string;
  review_from: [string, string];
  items: PlanItem[];
  sections: PlanSection[];
  percent: number;
  expected_score: number;
  earned_score: number;
  events: PlanEvent[];
  is_owner: boolean;
  can_edit: boolean;
  can_decide: boolean;
  can_review: boolean;
  can_reopen: boolean;
  can_report: boolean;
};

export type PlanRow = {
  user_id: number;
  full_name: string;
  department: string | null;
  position: string | null;
  picture_url: string | null;
  plan_id: number | null;
  status: PlanStatus | null;
  percent: number;
  teaching_hours: number;
  expected_score: number;
  reviewed_semesters: number[];
  waiting: boolean;
};

/** Semestrning oxirgi tahlili (mudir xulosasini yangilashi mumkin). */
export const reviewOf = (plan: WorkPlan, semester: 1 | 2) => plan.events.findLast((e) => e.action === "reviewed" && e.semester === semester);
export const lastEvent = (plan: WorkPlan, ...actions: string[]) => plan.events.findLast((e) => actions.includes(e.action));
