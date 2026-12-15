import { redirect } from "next/navigation";
import EmployeesView from "@/components/employees/EmployeesView";
import { getMe } from "@/lib/auth";
import { getDepartments } from "@/lib/departments";
import { getEmployees } from "@/lib/employees";

export default async function EmployeesPage() {
  const me = await getMe();
  if (!me?.capabilities.can_monitor && !me?.capabilities.has_team) redirect("/dashboard");
  const [employees, departments] = await Promise.all([getEmployees(), getDepartments()]);
  return <EmployeesView employees={employees} departments={departments} viewer={{ isAdmin: me.capabilities.is_admin, isSuper: me.role === "super_admin" }} />;
}
