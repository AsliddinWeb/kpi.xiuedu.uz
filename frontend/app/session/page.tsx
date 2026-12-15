"use client";

import { IconLoader2 } from "@/components/icons";
import { useTranslations } from "next-intl";
import { useEffect } from "react";
import { refreshSession, safeNext } from "@/lib/client";

/** Access token muddati tugagan: refresh token bilan jimgina yangilab, odamni o'z sahifasiga qaytaradi. */
export default function SessionPage() {
  const t = useTranslations("ui");

  useEffect(() => {
    const next = safeNext(new URLSearchParams(window.location.search).get("next"));
    void refreshSession().then((ok) => {
      window.location.replace(ok ? next : `/login?next=${encodeURIComponent(next)}`);
    });
  }, []);

  return (
    <div className="flex min-h-screen items-center justify-center gap-2.5 text-sm text-text-2" role="status">
      <IconLoader2 size={18} className="animate-spin" />
      {t("checkingSession")}
    </div>
  );
}
