import { apiGet } from "@/lib/server";
import type { Track } from "@/lib/types";

export type AcademicDegree = "none" | "phd" | "dsc" | "dotsent" | "professor";

export type Employee = {
  id: number;
  email: string;
  full_name: string;
  role: string;
  role_locked: boolean;
  auth_provider: "local" | "hemis";
  manager_id: number | null;
  department_id: number | null;
  position_id: number | null;
  kpi_template_id: number | null;
  kpi_track: Track | null;
  track_locked: boolean;
  is_teacher: boolean;
  totp_enabled: boolean;
  academic_degree: AcademicDegree;
  bonus_fund_override: number | null;
  is_active: boolean;
  is_restricted: boolean;
  theme_preference: string;
  last_login_at: string | null;
  created_at: string | null;
  hemis_phone: string | null;
  hemis_picture_url: string | null;
  /** Tizimda saqlangan HEMIS rasmi (/api/v1/users/{id}/photo) */
  photo_url: string | null;
  hemis_positions: { position: string | null; department: string | null; form: string | null; rate: string | null; kind?: "teacher" | "employee"; active?: boolean }[] | null;
  hemis_last_synced_at: string | null;
  hemis_employee_id_number: string | null;
  hemis_image_url: string | null;
  hemis_academic_degree_name: string | null;
  hemis_academic_rank_name: string | null;
  hemis_staff_position_name: string | null;
  hemis_employment_status_name: string | null;
  hemis_department_name: string | null;
  hemis_rest_synced_at: string | null;
  hemis_sync_error: string | null;
};

export const getEmployees = async () => (await apiGet<Employee[]>("/users")) ?? [];
export const getEmployee = (id: number) => apiGet<Employee>(`/users/${id}`);
