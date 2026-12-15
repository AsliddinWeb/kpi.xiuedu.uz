import { apiGet } from "@/lib/server";

export type Position = {
  id: number;
  department_id: number;
  title: string;
  bonus_fund: number | null;
  minimal_score: number | null;
  inherited_from_department_id: number | null;
};
export type DepartmentType = "faculty" | "kafedra" | "administrative";
export type Department = { id: number; name: string; department_type: DepartmentType; parent_department_id: number | null; positions: Position[] };

export const getDepartments = async () => (await apiGet<Department[]>("/departments")) ?? [];
export const getDepartment = (id: number) => apiGet<Department>(`/departments/${id}`);
