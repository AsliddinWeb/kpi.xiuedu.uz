import { apiGet } from "@/lib/server";

export type SummaryType = "semester_review" | "year_end" | "early_warning";
export type Summary = {
  id: number;
  type: SummaryType;
  period: string;
  half: number | null;
  generated_by_id: number;
  generated_by_name: string;
  generated_at: string;
  payload: Record<string, unknown>;
};

export const getSummaries = async (type?: SummaryType) => (await apiGet<Summary[]>(`/summaries${type ? `?type=${type}` : ""}`)) ?? [];
