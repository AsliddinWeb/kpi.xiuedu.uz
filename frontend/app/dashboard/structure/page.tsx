import { redirect } from "next/navigation";
import StructureView from "@/components/structure/StructureView";
import { getMe } from "@/lib/auth";
import { getDepartments } from "@/lib/departments";

export default async function StructurePage() {
  const me = await getMe();
  if (!me?.capabilities.is_admin) redirect("/dashboard");
  return <StructureView initial={await getDepartments()} />;
}
