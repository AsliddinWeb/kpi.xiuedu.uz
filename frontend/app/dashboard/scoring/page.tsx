import { redirect } from "next/navigation";
import Desk from "@/components/desk/Desk";
import { getMe } from "@/lib/auth";
import { apiGet } from "@/lib/server";
import { REVIEW_CATEGORIES, type Ariza } from "@/lib/types";

export default async function Page() {
  const me = await getMe();
  if (!me?.capabilities.can_score) redirect("/dashboard");
  const queue = await apiGet<{ total: number; items: Ariza[] }>("/arizalar?scope=score&status=verified&limit=30");
  return <Desk mode="score" categories={[...REVIEW_CATEGORIES]} initial={queue ?? { total: 0, items: [] }} />;
}
