import { redirect } from "next/navigation";
import AuthShell from "@/components/auth/AuthShell";
import { getMe } from "@/lib/auth";
import { resolveTheme } from "@/lib/theme";
import LoginForm from "./LoginForm";

export default async function LoginPage({ searchParams }: { searchParams: Promise<{ error?: string; step?: string; next?: string }> }) {
  const [user, { error, step, next }] = await Promise.all([getMe(), searchParams]);
  if (user) redirect("/dashboard");
  return (
    <AuthShell theme={await resolveTheme(user)} authenticated={false}>
      <LoginForm hemisError={error} totp={step === "totp"} next={next} />
    </AuthShell>
  );
}
