import ProfileView from "@/components/profile/ProfileView";
import { getMe } from "@/lib/auth";

export default async function ProfilePage() {
  const user = await getMe();
  return user && <ProfileView user={user} />;
}
