"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BookOpen,
  Briefcase,
  FileText,
  LayoutDashboard,
  MessageSquareCode,
  PanelLeftClose,
  PanelLeftOpen,
  Settings,
  Sparkles,
  X,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { BrandMark } from "@/components/shared/BrandMark";
import { useAuth } from "@/lib/auth-context";
import { formatUserInitials } from "@/lib/api-client";

export const DASHBOARD_NAV_ITEMS = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard, exact: true },
  { href: "/dashboard/resume", label: "Resume Analysis", icon: FileText },
  { href: "/dashboard/jobs", label: "Job Discovery", icon: Briefcase },
  { href: "/dashboard/interview", label: "Interview Preparation", icon: MessageSquareCode },
  { href: "/dashboard/assistant", label: "AI Career Assistant", icon: Sparkles },
  { href: "/dashboard/knowledge", label: "Knowledge Base", icon: BookOpen },
  { href: "/dashboard/settings", label: "Settings", icon: Settings },
];

export interface SidebarProps {
  collapsed: boolean;
  onToggleCollapse: () => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

export function Sidebar({
  collapsed,
  onToggleCollapse,
  mobileOpen,
  onCloseMobile,
}: SidebarProps) {
  const pathname = usePathname();
  const { user } = useAuth();
  const initials = formatUserInitials(user?.full_name);

  const isActive = (href: string, exact?: boolean) => {
    const cleanHref = href.split("?")[0].split("#")[0];
    if (href.includes("?") || href.includes("#")) return false;
    if (exact) return pathname === cleanHref;
    return pathname === cleanHref || pathname.startsWith(`${cleanHref}/`);
  };

  const renderNav = (isMobile: boolean) => (
    <div className="flex h-full flex-col bg-olive text-cream">
      <div
        className={cn(
          "flex h-16 shrink-0 items-center border-b border-cream/12 px-5",
          !isMobile && collapsed ? "justify-center px-3" : "justify-between"
        )}
      >
        <Link
          href="/"
          className="inline-flex items-center focus:outline-none"
          onClick={isMobile ? onCloseMobile : undefined}
        >
          <BrandMark theme="dark" compact={!isMobile && collapsed} />
        </Link>

        {isMobile ? (
          <button
            type="button"
            onClick={onCloseMobile}
            aria-label="Close navigation menu"
            className="rounded-lg p-1.5 text-cream/80 transition-colors hover:bg-cream/10 hover:text-cream cursor-pointer"
          >
            <X className="h-5 w-5" />
          </button>
        ) : (
          !collapsed && (
            <button
              type="button"
              onClick={onToggleCollapse}
              aria-label="Collapse sidebar"
              className="rounded-lg p-1.5 text-cream/65 transition-colors hover:bg-cream/10 hover:text-cream cursor-pointer"
            >
              <PanelLeftClose className="h-4 w-4" />
            </button>
          )
        )}
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-5" aria-label="Dashboard navigation">
        {!isMobile && collapsed && (
          <button
            type="button"
            onClick={onToggleCollapse}
            aria-label="Expand sidebar"
            className="mb-3 flex h-9 w-full items-center justify-center rounded-lg text-cream/70 transition-colors hover:bg-cream/10 hover:text-cream cursor-pointer"
          >
            <PanelLeftOpen className="h-4 w-4" />
          </button>
        )}

        {(isMobile || !collapsed) && (
          <p className="mb-2.5 px-3 text-[11px] font-semibold uppercase tracking-[0.12em] text-cream/50">
            Workspace
          </p>
        )}

        <ul className="space-y-1">
          {DASHBOARD_NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = isActive(item.href, item.exact);
            return (
              <li key={item.label}>
                <Link
                  href={item.href}
                  onClick={isMobile ? onCloseMobile : undefined}
                  title={!isMobile && collapsed ? item.label : undefined}
                  className={cn(
                    "group relative flex items-center gap-3 rounded-lg px-3 py-2.5 text-[13.5px] font-medium transition-all duration-150",
                    !isMobile && collapsed && "justify-center px-2",
                    active
                      ? "bg-sage text-olive font-semibold shadow-[0_1px_3px_rgba(48,59,39,0.25)]"
                      : "text-cream/82 hover:bg-cream/10 hover:text-cream"
                  )}
                >
                  <Icon
                    className={cn(
                      "h-[17px] w-[17px] shrink-0 transition-colors",
                      active ? "text-olive" : "text-cream/65 group-hover:text-cream"
                    )}
                  />
                  {(isMobile || !collapsed) && (
                    <span className="truncate">{item.label}</span>
                  )}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>

      <div className="shrink-0 border-t border-cream/12 p-3">
        <Link
          href="/dashboard/settings"
          onClick={isMobile ? onCloseMobile : undefined}
          className={cn(
            "flex items-center gap-3 rounded-lg p-2.5 transition-colors hover:bg-cream/10",
            !isMobile && collapsed && "justify-center"
          )}
        >
          <span className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-sage/25 text-xs font-bold text-cream border border-sage/40">
            {initials}
          </span>
          {(isMobile || !collapsed) && (
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-semibold text-cream">
                {user?.full_name ?? "Account"}
              </p>
              <p className="truncate text-xs text-cream/62">
                {user?.email ?? ""}
              </p>
            </div>
          )}
        </Link>
      </div>
    </div>
  );

  return (
    <>
      <aside
        className={cn(
          "hidden lg:fixed lg:inset-y-0 lg:left-0 lg:z-30 lg:flex lg:flex-col border-r border-olive-deep/40 transition-[width] duration-200 ease-out",
          collapsed ? "lg:w-[76px]" : "lg:w-[264px]"
        )}
      >
        {renderNav(false)}
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden" role="dialog" aria-modal="true">
          <div
            className="fixed inset-0 bg-olive-deep/55 backdrop-blur-[2px]"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <aside className="fixed inset-y-0 left-0 z-10 w-[272px] max-w-[85vw] shadow-[0_24px_60px_rgba(48,59,39,0.45)]">
            {renderNav(true)}
          </aside>
        </div>
      )}
    </>
  );
}
