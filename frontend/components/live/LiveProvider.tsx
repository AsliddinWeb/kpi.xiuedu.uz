"use client";

import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { api, refreshSession, sinceRefresh } from "@/lib/client";
import type { Badges } from "@/lib/types";

const POLL_MS = 20_000;
const REFRESH_MS = 10 * 60_000;
const EMPTY: Badges = { unread: 0, returned: 0, review: 0, score: 0, acts: 0, recommend: 0, plans: 0 };

const LiveContext = createContext<{ badges: Badges; version: number; pull: () => Promise<void> }>({
  badges: EMPTY,
  version: 0,
  pull: async () => {},
});

export const useBadges = () => useContext(LiveContext);

/** Boshqa odamning amali (xulosa, ball, akt) sahifani yangilamasdan ko'rinishi uchun: son o'zgarsa `reload` chaqiriladi. */
export function useLiveReload(reload: () => void) {
  const { version } = useBadges();
  const latest = useRef(reload);
  useEffect(() => {
    latest.current = reload;
  });
  const seen = useRef(version);
  useEffect(() => {
    if (seen.current === version) return;
    seen.current = version;
    latest.current();
  }, [version]);
}

export function LiveProvider({ initial, children }: { initial: Badges | null; children: ReactNode }) {
  const [badges, setBadges] = useState(initial ?? EMPTY);
  const [version, setVersion] = useState(0);
  const snapshot = useRef(JSON.stringify(initial ?? EMPTY));
  const lastActive = useRef(0);

  const pull = useCallback(async () => {
    const next = await api<Badges>("/notifications/badges").catch(() => null);
    if (!next) return;
    const text = JSON.stringify(next);
    if (text === snapshot.current) return;
    snapshot.current = text;
    setBadges(next);
    setVersion((v) => v + 1);
  }, []);

  useEffect(() => {
    const touch = () => {
      lastActive.current = Date.now();
    };
    touch();
    const events = ["pointerdown", "keydown", "scroll"] as const;
    events.forEach((e) => window.addEventListener(e, touch, { passive: true }));

    const poll = setInterval(() => {
      // Odam ishlamayotgan bo'lsa so'rov ham ketmaydi: ochiq qolgan varaq sessiyani cheksiz uzaytirmasligi kerak.
      if (document.hidden || Date.now() - lastActive.current > REFRESH_MS) return;
      void (sinceRefresh() > REFRESH_MS ? refreshSession().then(pull) : pull());
    }, POLL_MS);
    const onVisible = () => {
      if (document.hidden) return;
      touch();
      void pull();
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      clearInterval(poll);
      document.removeEventListener("visibilitychange", onVisible);
      events.forEach((e) => window.removeEventListener(e, touch));
    };
  }, [pull]);

  return <LiveContext value={{ badges, version, pull }}>{children}</LiveContext>;
}
