"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Bell,
  ChevronRight,
  LogOut,
  Menu,
  Search,
  Settings,
  User,
} from "lucide-react";
import { useAuth } from "@/lib/auth-context";
import { apiRequest, formatUserInitials } from "@/lib/api-client";
import type { CareerRecommendationRecord } from "@/types/api";

export interface HeaderProps {
  onOpenMobileMenu: () => void;
}

const ROUTE_LABELS: Record<string, string> = {
  dashboard: "Dashboard",
  resume: "Resume Analysis",
  jobs: "Job Discovery",
  discover: "Details",
  live: "Details",
  interview: "Interview Preparation",
  knowledge: "Knowledge Base",
  assistant: "AI Career Assistant",
  settings: "Settings",
};

export function Header({ onOpenMobileMenu }: HeaderProps) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, logout } = useAuth();
  const [searchQuery, setSearchQuery] = React.useState("");
  const [profileOpen, setProfileOpen] = React.useState(false);
  const [notificationsOpen, setNotificationsOpen] = React.useState(false);
  const [recs, setRecs] = React.useState<CareerRecommendationRecord[]>([]);
  const [recsLoaded, setRecsLoaded] = React.useState(false);
  const menuRef = React.useRef<HTMLDivElement>(null);

  React.useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(event.target as Node)) {
        setProfileOpen(false);
        setNotificationsOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const loadRecommendations = async () => {
    try {
      const items = await apiRequest<CareerRecommendationRecord[]>(
        "/api/v1/career/intelligence/recommendations",
        { cacheTtlMs: 30_000 }
      );
      setRecs(items.slice(0, 4));
    } catch {
      setRecs([]);
    } finally {
      setRecsLoaded(true);
    }
  };

  const segments = pathname.split("/").filter(Boolean);
  const breadcrumbs = segments.map((seg, index) => {
    const href = "/" + segments.slice(0, index + 1).join("/");
    const label =
      ROUTE_LABELS[seg] ?? (seg.length > 20 ? "Details" : decodeURIComponent(seg));
    return { href, label, isLast: index === segments.length - 1 };
  });

  const handleSearchSubmit = (event: React.FormEvent) => {
    event.preventDefault();
    const trimmed = searchQuery.trim();
    if (!trimmed) {
      router.push("/dashboard/jobs");
      return;
    }
    router.push(`/dashboard/jobs?q=${encodeURIComponent(trimmed)}`);
  };

  const handleLogout = async () => {
    setProfileOpen(false);
    await logout();
    router.replace("/login");
  };

  const firstName = user?.full_name?.trim().split(/\s+/)[0] || "Account";
  const initials = formatUserInitials(user?.full_name);

  return (
    <header className="sticky top-0 z-20 flex h-16 shrink-0 items-center justify-between gap-4 border-b border-olive/12 bg-cream/92 px-4 backdrop-blur-md sm:px-6 lg:px-10">
      <div className="flex min-w-0 items-center gap-3">
        <button
          type="button"
          onClick={onOpenMobileMenu}
          aria-label="Open navigation menu"
          className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-olive/20 bg-cream-elevated text-olive transition-colors hover:bg-sage/20 lg:hidden cursor-pointer"
        >
          <Menu className="h-4 w-4" />
        </button>

        <nav aria-label="Breadcrumb" className="min-w-0">
          <ol className="flex items-center gap-1.5 text-sm">
            {breadcrumbs.map((crumb, idx) => (
              <li key={crumb.href} className="flex min-w-0 items-center gap-1.5">
                {idx > 0 && (
                  <ChevronRight
                    className="h-3.5 w-3.5 shrink-0 text-olive/40"
                    aria-hidden="true"
                  />
                )}
                {crumb.isLast ? (
                  <span className="truncate font-semibold text-olive">
                    {crumb.label}
                  </span>
                ) : (
                  <Link
                    href={crumb.href}
                    className="hidden sm:inline truncate text-olive/60 hover:text-olive transition-colors"
                  >
                    {crumb.label}
                  </Link>
                )}
              </li>
            ))}
          </ol>
        </nav>
      </div>

      <div className="flex items-center gap-2 sm:gap-3" ref={menuRef}>
        <form
          onSubmit={handleSearchSubmit}
          className="relative hidden md:block md:w-64 lg:w-72"
        >
          <Search
            className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-olive/45"
            aria-hidden="true"
          />
          <input
            type="search"
            value={searchQuery}
            onChange={(event) => setSearchQuery(event.target.value)}
            placeholder="Search jobs, skills..."
            aria-label="Global search"
            className="h-9 w-full rounded-lg border border-olive/18 bg-cream-elevated pl-9 pr-3 text-sm text-olive placeholder:text-olive/45 transition-colors focus:border-olive focus:outline-none"
          />
        </form>

        <div className="relative">
          <button
            type="button"
            onClick={() => {
              const nextOpen = !notificationsOpen;
              setNotificationsOpen(nextOpen);
              setProfileOpen(false);
              if (nextOpen) void loadRecommendations();
            }}
            aria-label="Career recommendations"
            className="relative inline-flex h-9 w-9 items-center justify-center rounded-lg border border-olive/18 bg-cream-elevated text-olive transition-colors hover:bg-sage/20 cursor-pointer"
          >
            <Bell className="h-4 w-4" />
            {recs.length > 0 && (
              <span
                className="absolute right-2 top-2 h-2 w-2 rounded-full bg-sage ring-2 ring-cream-elevated"
                aria-hidden="true"
              />
            )}
          </button>

          {notificationsOpen && (
            <div className="absolute right-0 mt-2 w-72 sm:w-80 rounded-xl border border-olive/16 bg-cream-elevated p-2 shadow-[0_18px_45px_rgba(61,74,50,0.14)]">
              <div className="flex items-center justify-between px-3 py-2 border-b border-olive/10">
                <p className="text-xs font-semibold text-olive">Career Updates</p>
                {recs.length > 0 && (
                  <span className="rounded bg-sage/35 px-1.5 py-0.5 text-[10px] font-bold text-olive">
                    {recs.length}
                  </span>
                )}
              </div>
              {!recsLoaded ? (
                <p className="px-3 py-4 text-xs text-olive/60">Loading updates...</p>
              ) : recs.length === 0 ? (
                <p className="px-3 py-4 text-xs text-olive/65">
                  No recommendations yet. Upload and analyze a resume or create a career goal.
                </p>
              ) : (
                <div className="divide-y divide-olive/10">
                  {recs.map((item) => (
                    <div key={item.id} className="px-3 py-2.5">
                      <p className="text-xs font-semibold text-olive">{item.title}</p>
                      <p className="mt-0.5 text-xs text-olive/70 line-clamp-2">
                        {item.suggested_action}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

        <div className="relative">
          <button
            type="button"
            onClick={() => {
              setProfileOpen((prev) => !prev);
              setNotificationsOpen(false);
            }}
            aria-label="Open profile menu"
            className="flex items-center gap-2 rounded-lg border border-olive/18 bg-cream-elevated p-1 pr-2.5 transition-colors hover:bg-sage/20 cursor-pointer"
          >
            <span className="inline-flex h-7 w-7 items-center justify-center rounded-md bg-olive text-xs font-bold text-cream">
              {initials}
            </span>
            <span className="hidden sm:inline text-xs font-semibold text-olive">
              {firstName}
            </span>
          </button>

          {profileOpen && (
            <div className="absolute right-0 mt-2 w-56 rounded-xl border border-olive/16 bg-cream-elevated p-1.5 shadow-[0_18px_45px_rgba(61,74,50,0.14)]">
              <div className="border-b border-olive/10 px-3 py-2.5">
                <p className="truncate text-sm font-semibold text-olive">
                  {user?.full_name}
                </p>
                <p className="truncate text-xs text-olive/62">{user?.email}</p>
              </div>
              <div className="py-1">
                <Link
                  href="/dashboard/settings"
                  onClick={() => setProfileOpen(false)}
                  className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs font-medium text-olive/85 hover:bg-sage/20 hover:text-olive"
                >
                  <User className="h-3.5 w-3.5 text-olive/60" />
                  Profile & Preferences
                </Link>
                <Link
                  href="/dashboard/settings"
                  onClick={() => setProfileOpen(false)}
                  className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs font-medium text-olive/85 hover:bg-sage/20 hover:text-olive"
                >
                  <Settings className="h-3.5 w-3.5 text-olive/60" />
                  Account Settings
                </Link>
              </div>
              <div className="border-t border-olive/10 pt-1">
                <button
                  type="button"
                  onClick={() => void handleLogout()}
                  className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-xs font-medium text-olive/80 hover:bg-sage/20 hover:text-olive cursor-pointer"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  Sign Out
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
