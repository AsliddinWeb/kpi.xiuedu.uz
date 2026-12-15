import { notFound } from "next/navigation";
import EmployeeView from "@/components/employees/EmployeeView";
import { getMe } from "@/lib/auth";
import { getDepartments } from "@/lib/departments";
import { getEmployee, getEmployees } from "@/lib/employees";

export default async function EmployeePage({ params }: { params: Promise<{ id: string }> }) {
  const [me, { id }] = await Promise.all([getMe(), params]);
  const employee = /^\d+$/.test(id) ? await getEmployee(Number(id)) : null;
  if (!me || !employee) notFound();
  const [employees, departments] = await Promise.all([getEmployees(), getDepartments()]);
  return <EmployeeView employee={employee} employees={employees} departments={departments} viewer={{ id: me.id, isAdmin: me.capabilities.is_admin, isSuper: me.role === "super_admin" }} />;
}
