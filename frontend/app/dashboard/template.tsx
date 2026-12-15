import type { ReactNode } from "react";

/** Har bir bo'limga o'tilganda qayta chiziladi: sahifa qismlari ketma-ket kirib keladi. */
export default function DashboardTemplate({ children }: { children: ReactNode }) {
  return <div className="page-enter">{children}</div>;
}
