import { apiGet } from "@/lib/server";

export type TeamMember = {
  user_id: number;
  full_name: string;
  email: string;
  role: string;
  latest_period: string | null;
  latest_status: string | null;
  latest_score: number | null;
};
export type OrganizationSummary = {
  total_employees: number;
  total_departments: number;
  total_positions: number;
  results_computed: number;
  results_approved: number;
  average_score: number | null;
};
export type DepartmentComparisonRow = { department_id: number; department_name: string; employee_count: number; average_score: number | null };
export type LeaderboardRow = {
  user_id: number;
  full_name: string;
  department_name: string | null;
  position_title: string | null;
  total_score: number;
  template_max_score: number;
};

const withPeriod = (path: string, period?: string) => (period ? `${path}?period=${period}` : path);

export const getTeamSummary = async (period?: string) => (await apiGet<TeamMember[]>(withPeriod("/dashboard/team-summary", period))) ?? [];
export const getOrganizationSummary = (period?: string) => apiGet<OrganizationSummary>(withPeriod("/dashboard/organization-summary", period));
export const getDepartmentComparison = async (period?: string) =>
  (await apiGet<DepartmentComparisonRow[]>(withPeriod("/dashboard/department-comparison", period))) ?? [];
export const getLeaderboard = async (templateId: number, period: string) =>
  (await apiGet<LeaderboardRow[]>(`/dashboard/leaderboard?kpi_template_id=${templateId}&period=${period}`)) ?? [];
