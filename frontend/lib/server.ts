import { getLocale } from "next-intl/server";
import { cookies } from "next/headers";
import { cache } from "react";

const INTERNAL_URL = process.env.INTERNAL_API_URL ?? "http://backend:8000";

/** Server komponentlardan backendga so'rov. Xato yoki ruxsat yo'qligida null qaytadi. */
export const apiGet = cache(async <T>(path: string): Promise<T | null> => {
  const [jar, locale] = await Promise.all([cookies(), getLocale()]);
  const load = () => fetch(`${INTERNAL_URL}/api/v1${path}`, {
    headers: { cookie: jar.toString(), "Accept-Language": locale },
    cache: "no-store",
  });
  // Backend qayta ishga tushganda yoki ulanish uzilib qolganda bitta qayta urinish: o'qish so'rovi xavfsiz takrorlanadi.
  const res = await load().catch(async () => {
    await new Promise((resolve) => setTimeout(resolve, 400));
    return load();
  });
  return res.ok ? ((await res.json()) as T) : null;
}) as <T>(path: string) => Promise<T | null>;
