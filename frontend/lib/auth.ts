import { apiGet } from "@/lib/server";
import type { Employee } from "@/lib/employees";
import type { Capabilities } from "@/lib/types";

export type Me = Employee & { sidebar_collapsed: boolean; capabilities: Capabilities };

export const getMe = () => apiGet<Me>("/auth/me");
