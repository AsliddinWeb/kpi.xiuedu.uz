"use client";

import { useState, type ReactNode } from "react";
import { LiveProvider } from "@/components/live/LiveProvider";
import { ToastProvider } from "@/components/ui/Toast";
import { api } from "@/lib/client";
import type { Badges } from "@/lib/types";
import MobileTabBar from "./MobileTabBar";
import Sidebar from "./Sidebar";
import type { Viewer } from "./nav-items";

export default function DashboardShell({
  viewer,
  initialCollapsed,
  brandName,
  brandLogoUrl,
  badges,
  topbar,
  children,
}: {
  viewer: Viewer;
  initialCollapsed: boolean;
  brandName: string;
  brandLogoUrl: string | null;
  badges: Badges | null;
  topbar: ReactNode;
  children: ReactNode;
}) {
  const [collapsed, setCollapsed] = useState(initialCollapsed);

  function toggle() {
    setCollapsed(!collapsed);
    void api("/users/me", { method: "PATCH", json: { sidebar_collapsed: !collapsed } }).catch(() => {});
  }

  return (
    <ToastProvider>
      <LiveProvider initial={badges}>
        <div className="min-h-screen">
          <Sidebar viewer={viewer} collapsed={collapsed} onToggle={toggle} brandName={brandName} brandLogoUrl={brandLogoUrl} />
          <div
            className="relative min-h-screen pb-28 transition-[padding-left] duration-300 lg:pb-0 lg:pl-[var(--sidebar-w)] print:!p-0"
            style={{ "--sidebar-w": collapsed ? "5.5rem" : "16.75rem" } as React.CSSProperties}
          >
            {topbar}
            {children}
          </div>
          <MobileTabBar viewer={viewer} />
        </div>
      </LiveProvider>
    </ToastProvider>
  );
}
