import { fmtDate, fmtScore } from "@/lib/format";

type Translate = ((key: string, values?: Record<string, string | number>) => string) & { has: (key: string) => boolean };
/** Tarjima bo'lmasa, qiymatning o'zi ko'rsatiladi. */
const VALUE_GROUP: Record<string, string> = {
  role: "roles", slot: "slot", track: "track", kpi_track: "track", category: "category", directions: "category",
  stage: "governance.stageValues", reason: "auditLog.reasons", method: "auditLog.methods",
};
const HIDDEN = new Set(["old_template_id", "new_template_id", "unmatched_arizalar", "position_id", "department_id", "room"]);
const isRecord = (value: unknown): value is Record<string, unknown> => value !== null && typeof value === "object" && !Array.isArray(value);

/** Audit yozuvidagi texnik tafsilotni odam o'qiydigan qatorlarga aylantiradi. */
export function describeDetails(details: Record<string, unknown> | null, t: Translate, people: Map<number, string>): string[] {
  if (!details) return [];
  const label = (key: string) => (t.has(`auditLog.details.${key}`) ? t(`auditLog.details.${key}`) : key);

  function show(key: string, value: unknown): string {
    if (value === null || value === undefined || value === "") return t("auditLog.empty");
    if (Array.isArray(value)) return value.length ? value.map((item) => show(key, item)).join(", ") : t("auditLog.empty");
    if (typeof value === "boolean") return t(value ? "auditLog.yes" : "auditLog.no");
    if (typeof value === "number") return (key === "users" && people.get(value)) || fmtScore(value);
    if (isRecord(value)) return Object.entries(value).map(([k, v]) => `${label(k)}: ${show(k, v)}`).join("; ");
    const text = String(value);
    const group = VALUE_GROUP[key];
    if (group && t.has(`${group}.${text}`)) return t(`${group}.${text}`);
    return /^\d{4}-\d{2}-\d{2}$/.test(text) ? fmtDate(text) : text;
  }
  const change = (key: string, before: unknown, after: unknown) => `${label(key)}: ${show(key, before)} → ${show(key, after)}`;

  const lines: string[] = [];
  const { before, after, ...rest } = details;
  if (isRecord(before) && isRecord(after)) {
    for (const key of Object.keys(after)) if (JSON.stringify(before[key]) !== JSON.stringify(after[key])) lines.push(change(key, before[key], after[key]));
  } else if (before !== undefined || after !== undefined) {
    lines.push(change(Array.isArray(after) ? "users" : "role", before, after));
  }
  for (const [key, value] of Object.entries(rest)) {
    if (HIDDEN.has(key) || value === null) continue;
    if (key === "changes" && isRecord(value)) {
      for (const [field, pair] of Object.entries(value)) if (!HIDDEN.has(field) && Array.isArray(pair)) lines.push(change(field, pair[0], pair[1]));
    } else lines.push(`${label(key)}: ${show(key, value)}`);
  }
  return lines;
}
