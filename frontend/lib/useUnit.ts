import { useTranslations } from "next-intl";

/** Ish hajmining o'lchov birligi bazada o'zbekcha saqlanadi, ekranda tanlangan tilda ko'rsatiladi. */
export function useUnit() {
  const t = useTranslations("units");
  return (unit: string) => (t.has(unit) ? t(unit) : unit);
}
