export function fmtScore(value: number | null | undefined): string {
  if (value == null) return "–";
  return String(Math.round(value * 100) / 100).replace(".", ",");
}

/** "2,5" ham, "2.5" ham qabul qilinadi. */
export function parseScore(text: string): number | null {
  const value = Number(text.trim().replace(",", "."));
  return text.trim() !== "" && Number.isFinite(value) ? value : null;
}

const pad = (n: number) => String(n).padStart(2, "0");

/** Server va brauzerda bir xil natija beradi (Intl'ning uz lokali muhitlarda farq qiladi). */
export function fmtDate(iso: string | null | undefined): string {
  if (!iso) return "–";
  if (iso.includes("T")) return fmtDateTime(iso).slice(0, 10); // vaqt UTC'da keladi: yarim tundan keyin kun adashmasin
  const [y, m, d] = iso.slice(0, 10).split("-");
  return `${d}.${m}.${y}`;
}

export function fmtDateTime(iso: string | null | undefined): string {
  if (!iso) return "–";
  const t = new Date(new Date(iso).getTime() + 5 * 3600_000); // Asia/Tashkent, yozgi vaqt yo'q
  return `${pad(t.getUTCDate())}.${pad(t.getUTCMonth() + 1)}.${t.getUTCFullYear()} ${pad(t.getUTCHours())}:${pad(t.getUTCMinutes())}`;
}

export function fmtSize(bytes: number | null): string {
  if (bytes == null) return "";
  return bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / 1024 / 1024).toFixed(1).replace(".", ",")} MB`;
}

/** Ishning to'liq balidan shu o'qituvchiga tegadigan ulush - backend/app/services/scoring.py: user_share. */
export function authorShare(raw: number, authors: number, split: boolean, cap: number | null): number {
  if (!split || authors <= 1) return raw;
  const share = raw / authors;
  return Math.round(Math.min(share, cap ?? share) * 100) / 100;
}

/** Serverda ham, brauzerda ham Toshkent bo'yicha bugungi kun: "2026-12-15". */
export function tashkentToday(): string {
  return new Date(Date.now() + 5 * 3600_000).toISOString().slice(0, 10);
}

export function currentAcademicYear(now = new Date()): string {
  const start = now.getMonth() >= 8 ? now.getFullYear() : now.getFullYear() - 1;
  return `${start}-${start + 1}`;
}
