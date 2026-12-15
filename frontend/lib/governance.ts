import { apiGet } from "@/lib/server";

export type CorrectionPlan = {
  id: number;
  user_id: number;
  user_full_name: string;
  period: string;
  stage: "individual_plan" | "load_reduction" | "warning" | "termination";
  reason: string;
  load_reduction_percent: number | null;
  status: "active" | "resolved";
  started_by_id: number;
  started_at: string;
  resolved_at: string | null;
  target_months: number;
  deadline_at: string | null;
  min_score_met: boolean | null;
  resolution_comment: string | null;
  load_restored: boolean;
  positive_dynamics: boolean;
};

export type ForceMajeure = {
  id: number;
  declared_by_id: number;
  declared_by_name: string;
  affected_user_id: number | null;
  affected_user_name: string | null;
  period: string;
  category: string;
  description: string;
  extension_days: number;
  status: "pending" | "acknowledged" | "resolved" | "rejected";
  started_at: string;
  resolved_at: string | null;
  event_date: string | null;
  expected_end_date: string | null;
  is_long_term: boolean;
  document_name: string | null;
  decision_comment: string | null;
  late_notice: boolean;
};

export type Incentive = {
  id: number;
  user_id: number;
  user_full_name: string;
  period: string;
  type: "monetary" | "title" | "certificate" | "training_trip" | "other";
  title: string;
  description: string | null;
  amount: number | null;
  decided_by_id: number;
  decided_at: string;
  status: "active" | "revoked";
  revoked_at: string | null;
  revoked_reason: string | null;
};

export type IncentiveRecommendation = {
  user_id: number;
  full_name: string;
  position_title: string;
  minimal_score: number;
  current_score: number;
  threshold_score: number;
};

export type PeriodDeadline = {
  period: string;
  ariza_deadline: string | null;
  extension_days: number;
  effective_deadline: string | null;
  recommendation_from: string;
  recommendation_until: string;
};

export const getCorrectionPlans = async () => (await apiGet<CorrectionPlan[]>("/correction-plans")) ?? [];
export const getForceMajeure = async () => (await apiGet<ForceMajeure[]>("/force-majeure")) ?? [];
export const getIncentives = async () => (await apiGet<Incentive[]>("/incentives")) ?? [];
