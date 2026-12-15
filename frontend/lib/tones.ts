import { IconBook, IconCertificate, IconCrown, IconHeart, IconMentor, IconMicroscope, IconPlanet, IconTeacher, type Icon } from "@/components/icons";
import type { CategoryCode } from "@/lib/types";

/** Nizomning har bir yo'nalishi butun tizimda bitta rang va bitta ikonda (logotipdagi kitob varaqlari). */
export const CATEGORY_ICON: Record<CategoryCode, Icon> = {
  methodical: IconBook,
  international: IconPlanet,
  science: IconMicroscope,
  social: IconHeart,
  leadership: IconCrown,
};

/** Shaxsiy ish reja bo'limlari o'ziga mos yo'nalish rangida. */
export const SECTIONS = {
  teaching: { icon: IconTeacher, color: "var(--c-leadership)" },
  methodical: { icon: IconBook, color: "var(--c-methodical)" },
  research: { icon: IconMicroscope, color: "var(--c-science)" },
  mentoring: { icon: IconMentor, color: "var(--c-social)" },
  development: { icon: IconCertificate, color: "var(--c-international)" },
} as const satisfies Record<string, { icon: Icon; color: string }>;

export const categoryColor = (code: CategoryCode | null) => (code ? `var(--c-${code})` : "var(--accent)");
export const tone = (color: string) => ({ "--tone": color }) as React.CSSProperties;
