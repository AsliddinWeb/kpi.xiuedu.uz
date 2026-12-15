import { redirect } from "next/navigation";
import Desk from "@/components/desk/Desk";
import { getMe } from "@/lib/auth";
import { apiGet } from "@/lib/server";
import type { Ariza } from "@/lib/types";

export default async function Page() {
  const me = await getMe();
  if (!me?.capabilities.review_categories.length) redirect("/dashboard");
  const queue = await apiGet<{ total: number; items: Ariza[] }>("/arizalar?scope=review&status=submitted&limit=30");
  return <Desk mode="review" categories={me?.capabilities.review_categories ?? []} initial={queue ?? { total: 0, items: [] }} />;
}
