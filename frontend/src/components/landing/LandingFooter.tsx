import Link from "next/link";
import { BrandMark } from "@/components/shared/BrandMark";

export function LandingFooter() {
  return (
    <footer className="border-t border-olive/14 bg-cream-muted/85">
      <div className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
        <div className="grid gap-10 sm:grid-cols-2 lg:grid-cols-12">
          <div className="lg:col-span-5">
            <Link href="/" className="inline-flex items-center">
              <BrandMark theme="light" />
            </Link>
            <p className="mt-4 max-w-sm text-sm leading-relaxed text-olive/72">
              Your AI-powered career companion. Understand your resume, explore
              matched roles, practice realistic interviews, and plan your next
              move with calm clarity.
            </p>
          </div>

          <div className="lg:col-span-2">
            <h3 className="font-mono text-[11px] font-bold uppercase tracking-[0.16em] text-olive">
              Product
            </h3>
            <ul className="mt-4 space-y-2.5 text-sm text-olive/72">
              <li>
                <Link href="/dashboard/resume" className="transition-colors hover:text-olive">
                  Resume Analysis
                </Link>
              </li>
              <li>
                <Link href="/dashboard/jobs" className="transition-colors hover:text-olive">
                  Job Discovery
                </Link>
              </li>
              <li>
                <Link href="/dashboard/interview" className="transition-colors hover:text-olive">
                  AI Interview
                </Link>
              </li>
              <li>
                <Link href="/dashboard/assistant" className="transition-colors hover:text-olive">
                  Career Assistant
                </Link>
              </li>
            </ul>
          </div>

          <div className="lg:col-span-2">
            <h3 className="font-mono text-[11px] font-bold uppercase tracking-[0.16em] text-olive">
              Resources
            </h3>
            <ul className="mt-4 space-y-2.5 text-sm text-olive/72">
              <li>
                <a href="#features" className="transition-colors hover:text-olive">
                  Features
                </a>
              </li>
              <li>
                <a href="#journey" className="transition-colors hover:text-olive">
                  Career Journey
                </a>
              </li>
              <li>
                <a href="#how-it-works" className="transition-colors hover:text-olive">
                  How It Works
                </a>
              </li>
              <li>
                <a href="#career-roadmap" className="transition-colors hover:text-olive">
                  Path Explorer
                </a>
              </li>
            </ul>
          </div>

          <div className="lg:col-span-3">
            <h3 className="font-mono text-[11px] font-bold uppercase tracking-[0.16em] text-olive">
              Company & Legal
            </h3>
            <ul className="mt-4 space-y-2.5 text-sm text-olive/72">
              <li>
                <a href="#about" className="transition-colors hover:text-olive">
                  About CareerPilot AI
                </a>
              </li>
              <li>
                <Link href="/dashboard/settings" className="transition-colors hover:text-olive">
                  Privacy Policy & Account
                </Link>
              </li>
              <li>
                <Link href="/login" className="transition-colors hover:text-olive">
                  Terms & Workspace Access
                </Link>
              </li>
              <li>
                <Link href="/register" className="transition-colors hover:text-olive">
                  Get Started / Contact
                </Link>
              </li>
            </ul>
          </div>
        </div>

        <div className="mt-12 flex flex-col items-start justify-between gap-3 border-t border-olive/12 pt-6 text-xs text-olive/62 sm:flex-row sm:items-center">
          <p>© 2026 CareerPilot AI. All rights reserved.</p>
          <p>
            Homepage previews illustrate product workflows, not guaranteed
            outcomes or live user metrics.
          </p>
        </div>
      </div>
    </footer>
  );
}
