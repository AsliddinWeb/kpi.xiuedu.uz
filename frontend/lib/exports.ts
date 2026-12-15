import { apiGet } from "@/lib/server";

export type PayrollExport = {
  id: number;
  period: string;
  status: "pending" | "completed" | "failed";
  format: "xlsx" | "pdf";
  file_url: string | null;
  generated_at: string | null;
};

export const getExports = async () => (await apiGet<PayrollExport[]>("/exports")) ?? [];
