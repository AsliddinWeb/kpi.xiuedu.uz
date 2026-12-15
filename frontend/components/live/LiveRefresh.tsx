"use client";

import { useRouter } from "next/navigation";
import { useLiveReload } from "./LiveProvider";

/** Serverda chizilgan sahifani yangilik kelganda joyida yangilaydi. */
export default function LiveRefresh() {
  const router = useRouter();
  useLiveReload(() => router.refresh());
  return null;
}
