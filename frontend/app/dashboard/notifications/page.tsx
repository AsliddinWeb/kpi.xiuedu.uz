import NotificationsView from "@/components/notifications/NotificationsView";
import { apiGet } from "@/lib/server";
import type { NotificationPage } from "@/lib/types";

const EMPTY: NotificationPage = { items: [], has_more: false, unread: { documents: 0, scores: 0, plans: 0, acts: 0, system: 0 } };

export default async function NotificationsPage() {
  return <NotificationsView initial={(await apiGet<NotificationPage>("/notifications?limit=30")) ?? EMPTY} />;
}
