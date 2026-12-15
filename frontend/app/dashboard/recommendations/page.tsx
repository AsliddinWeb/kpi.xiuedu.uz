import { redirect } from "next/navigation";
import RecommendationsView from "@/components/recommendations/RecommendationsView";
import { apiGet } from "@/lib/server";
import type { RecommendationSheet } from "@/lib/types";

export default async function RecommendationsPage() {
  const sheet = await apiGet<RecommendationSheet>("/recommendations");
  if (!sheet) redirect("/dashboard");
  return <RecommendationsView initial={sheet} />;
}
