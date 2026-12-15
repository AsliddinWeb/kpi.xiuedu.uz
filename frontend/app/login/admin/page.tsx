import { redirect } from "next/navigation";
import AuthShell from "@/components/auth/AuthShell";
import { getMe } from "@/lib/auth";
import { resolveTheme } from "@/lib/theme";
import AdminLoginForm from "./AdminLoginForm";

export default async function AdminLoginPage({ searchParams }: { searchParams: Promise<{ next?: string }> }) {
  const [user, { next }] = await Promise.all([getMe(), searchParams]);
  if (user) redirect("/dashboard");
  return (
    <AuthShell theme={await resolveTheme(user)} authenticated={false}>
      <AdminLoginForm next={next} />
    </AuthShell>
  );
}
