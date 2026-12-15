"use client";

import { IconChevronRight } from "@/components/icons";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { visibleNavItems, type Viewer } from "./nav-items";

export default function Breadcrumb({ viewer }: { viewer: Viewer }) {
  const t = useTranslations("nav");
  const pathname = usePathname();

  const segments = pathname.split("/").filter(Boolean);
  if (segments.length <= 2) return null;

  let path = "";
  // Raqamli ID va texnik bo'laklar ko'rsatilmaydi - faqat menyudagi bo'limlar.
  const crumbs = segments.flatMap((segment) => {
    path += `/${segment}`;
    const navItem = visibleNavItems(viewer).find((item) => item.href === path);
    return navItem ? [{ label: t(navItem.key), href: path }] : [];
  });

  // Sahifaning o'zida orqaga qaytish havolasi bor bo'limlarda takrorlanmaydi.
  if (crumbs.length < 2) return null;

  return (
    <nav aria-label="Breadcrumb" className="no-print mb-4 flex flex-wrap items-center gap-1.5 text-sm text-text-3">
      {crumbs.map((crumb, i) => {
        return (
          <span key={crumb.href} className="flex items-center gap-1.5">
            {i > 0 && <IconChevronRight size={14} className="shrink-0 text-text-3" />}
            <Link href={crumb.href} className="transition-colors hover:text-text-1">
              {crumb.label}
            </Link>
          </span>
        );
      })}
    </nav>
  );
}
