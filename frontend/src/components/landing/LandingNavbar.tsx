"use client";

import * as React from "react";
import Link from "next/link";
import { AnimatePresence, motion } from "framer-motion";
import { ArrowUpRight, Menu, X } from "lucide-react";
import { BrandMark } from "@/components/shared/BrandMark";

const NAV_LINKS = [
  { href: "#home", label: "Home" },
  { href: "#features", label: "Features" },
  { href: "#how-it-works", label: "How It Works" },
  { href: "#ai-interview", label: "AI Interview" },
  { href: "#about", label: "About" },
];

export function LandingNavbar() {
  const [mobileOpen, setMobileOpen] = React.useState(false);
  const [scrolled, setScrolled] = React.useState(false);

  React.useEffect(() => {
    const onScroll = () => {
      setScrolled(window.scrollY > 24);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  React.useEffect(() => {
    if (!mobileOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setMobileOpen(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [mobileOpen]);

  return (
    <header className="fixed inset-x-0 top-0 z-50 px-3 pt-3 sm:px-6 sm:pt-4">
      <div
        className={`mx-auto flex max-w-7xl items-center justify-between transition-all duration-300 ${
          scrolled
            ? "h-14 rounded-2xl border border-olive/18 bg-cream-elevated/88 px-4 shadow-[0_14px_40px_rgba(61,74,50,0.10)] backdrop-blur-xl sm:px-5"
            : "h-15 rounded-2xl border border-transparent bg-cream/60 px-2 backdrop-blur-sm sm:px-4"
        }`}
      >
        <Link
          href="/"
          className="inline-flex shrink-0 items-center rounded-lg focus-visible:outline-2 focus-visible:outline-olive"
          aria-label="CareerPilot AI Home"
        >
          <BrandMark theme="light" />
        </Link>

        <nav className="hidden items-center gap-1 lg:flex" aria-label="Primary">
          {NAV_LINKS.map((link) => (
            <a
              key={link.href}
              href={link.href}
              className="rounded-xl px-3.5 py-2 text-[13px] font-medium text-olive/76 transition-colors hover:bg-sage/18 hover:text-olive"
            >
              {link.label}
            </a>
          ))}
        </nav>

        <div className="hidden items-center gap-2 lg:flex">
          <Link
            href="/login"
            className="inline-flex h-9 items-center justify-center rounded-xl px-3.5 text-[13px] font-semibold text-olive/82 transition-colors hover:bg-sage/20 hover:text-olive"
          >
            Login
          </Link>
          <Link
            href="/register"
            className="group inline-flex h-9 items-center justify-center gap-1.5 rounded-xl bg-olive px-4 text-[13px] font-semibold text-cream transition-all hover:bg-olive-soft hover:shadow-[0_6px_18px_rgba(61,74,50,0.22)]"
          >
            Get Started
            <ArrowUpRight className="h-3.5 w-3.5 transition-transform duration-200 group-hover:translate-x-0.5 group-hover:-translate-y-0.5" />
          </Link>
        </div>

        <button
          type="button"
          onClick={() => setMobileOpen((prev) => !prev)}
          aria-label={mobileOpen ? "Close navigation menu" : "Open navigation menu"}
          aria-expanded={mobileOpen}
          className="inline-flex h-9 w-9 cursor-pointer items-center justify-center rounded-xl border border-olive/20 bg-cream-elevated text-olive transition-colors hover:bg-sage/20 lg:hidden"
        >
          <AnimatePresence mode="wait" initial={false}>
            <motion.span
              key={mobileOpen ? "close" : "open"}
              initial={{ opacity: 0, rotate: -45, scale: 0.85 }}
              animate={{ opacity: 1, rotate: 0, scale: 1 }}
              exit={{ opacity: 0, rotate: 45, scale: 0.85 }}
              transition={{ duration: 0.16 }}
              className="inline-flex"
            >
              {mobileOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
            </motion.span>
          </AnimatePresence>
        </button>
      </div>

      <AnimatePresence>
        {mobileOpen && (
          <motion.div
            initial={{ opacity: 0, y: -10, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -8, scale: 0.98 }}
            transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
            className="mx-auto mt-2 max-w-7xl overflow-hidden rounded-2xl border border-olive/18 bg-cream-elevated/96 p-4 shadow-[0_20px_50px_rgba(61,74,50,0.14)] backdrop-blur-xl lg:hidden"
          >
            <nav className="flex flex-col gap-1" aria-label="Mobile navigation">
              {NAV_LINKS.map((link, idx) => (
                <motion.a
                  key={link.href}
                  href={link.href}
                  initial={{ opacity: 0, x: -8 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: idx * 0.035, duration: 0.2 }}
                  onClick={() => setMobileOpen(false)}
                  className="rounded-xl px-3.5 py-2.5 text-sm font-medium text-olive/82 transition-colors hover:bg-sage/20 hover:text-olive"
                >
                  {link.label}
                </motion.a>
              ))}
              <div className="mt-3 grid grid-cols-2 gap-2.5 border-t border-olive/12 pt-3">
                <Link
                  href="/login"
                  onClick={() => setMobileOpen(false)}
                  className="inline-flex h-10 items-center justify-center rounded-xl border border-olive/22 text-sm font-semibold text-olive transition-colors hover:bg-sage/20"
                >
                  Login
                </Link>
                <Link
                  href="/register"
                  onClick={() => setMobileOpen(false)}
                  className="inline-flex h-10 items-center justify-center gap-1 rounded-xl bg-olive text-sm font-semibold text-cream transition-colors hover:bg-olive-soft"
                >
                  Get Started
                  <ArrowUpRight className="h-3.5 w-3.5" />
                </Link>
              </div>
            </nav>
          </motion.div>
        )}
      </AnimatePresence>
    </header>
  );
}
