import { apiGet } from "@/lib/server";
import type { Track } from "@/lib/types";

export type PublicLeaderboardRow = { full_name: string; department_name: string | null; total_score: number; template_max_score: number; track: Track };
export type PublicStats = {
  total_employees: number;
  total_departments: number;
  average_score: number | null;
  top_score: number | null;
  academic_year: string | null;
  arizalar_new: number;
  arizalar_in_review: number;
  arizalar_approved: number;
  arizalar_rejected: number;
};

export const getPublicLeaderboard = async () => (await apiGet<PublicLeaderboardRow[]>("/public/leaderboard")) ?? [];
export const getPublicStats = () => apiGet<PublicStats>("/public/stats");
