import ActsView from "@/components/acts/ActsView";
import { getMe } from "@/lib/auth";
import { apiGet } from "@/lib/server";
import type { Act } from "@/lib/types";

export default async function ActsPage() {
  const [me, acts] = await Promise.all([getMe(), apiGet<Act[]>("/acts")]);
  return <ActsView initial={acts ?? []} isAdmin={!!me?.capabilities.is_admin} />;
}
