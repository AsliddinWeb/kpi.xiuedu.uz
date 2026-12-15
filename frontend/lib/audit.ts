import { apiGet } from "@/lib/server";

export type AuditLogEntry = {
  id: number;
  user_id: number | null;
  user_full_name: string | null;
  action: string;
  entity: string;
  entity_id: number | null;
  ip_address: string | null;
  user_agent: string | null;
  details: Record<string, unknown> | null;
  created_at: string;
};
export type AuditLogPage = { total: number; items: AuditLogEntry[] };

export async function getAuditLog(limit: number, offset: number, filters: { action?: string; entity?: string; userId?: string }): Promise<AuditLogPage> {
  const query = new URLSearchParams({ limit: String(limit), offset: String(offset) });
  if (filters.action) query.set("action", filters.action);
  if (filters.entity) query.set("entity", filters.entity);
  if (filters.userId) query.set("user_id", filters.userId);
  return (await apiGet<AuditLogPage>(`/audit-log?${query}`)) ?? { total: 0, items: [] };
}
