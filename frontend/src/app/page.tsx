import Link from "next/link";
import {
  ArrowRight,
  BarChart3,
  Briefcase,
  CheckCircle2,
  Compass,
  FileSearch,
  MessageSquareCode,
  Sparkles,
  Target,
  Upload,
} from "lucide-react";
import { LandingNavbar } from "@/components/landing/LandingNavbar";
import { BrandMark } from "@/components/shared/BrandMark";

const FEATURES = [
  {
    icon: FileSearch,
    title: "AI Resume Analysis",
    description:
      "Evaluate structure, ATS compatibility, formatting clarity, and measurable impact across every section of your resume.",
  },
  {
    icon: Briefcase,
    title: "Intelligent Job Matching",
    description:
      "Surface relevant roles ranked by skill alignment, experience fit, preferred work mode, and compensation band.",
  },
  {
    icon: Target,
    title: "Skill Gap Detection",
    description:
      "Compare your current capabilities against target role requirements to pinpoint high-leverage skills worth developing.",
  },
  {
    icon: MessageSquareCode,
    title: "AI Interview Preparation",
    description:
      "Practice technical, behavioral, HR, and coding questions organized by role, experience level, and difficulty.",
  },
  {
    icon: Sparkles,
    title: "Career Assistant",
    description:
      "A focused conversational workspace designed for tailored resume feedback, job strategy, and role research.",
  },
  {
    icon: Compass,
    title: "Personalized Learning Roadmap",
    description:
      "Turn identified skill gaps into structured, week-by-week preparation plans aligned with your target roles.",
  },
];

const STEPS = [
  {
    step: "01",
    icon: Upload,
    title: "Upload Your Resume",
    description: "Drop in your PDF or DOCX resume to establish your baseline profile.",
  },
  {
    step: "02",
    icon: BarChart3,
    title: "Analyze Your Skills",
    description: "Review strengths, ATS readiness, formatting notes, and missing keywords.",
  },
  {
    step: "03",
    icon: Briefcase,
    title: "Discover Matching Jobs",
    description: "Filter opportunities by match score, location, experience, and salary.",
  },
  {
    step: "04",
    icon: MessageSquareCode,
    title: "Prepare for Interviews",
    description: "Drill role-specific questions with structured checklists and session tracking.",
  },
];

const ILLUSTRATIVE_STATS = [
  { value: "82/100", label: "Example Resume Score" },
  { value: "24", label: "Sample Matched Roles" },
  { value: "78%", label: "Illustrative Skill Coverage" },
  { value: "4", label: "Interview Practice Tracks" },
];

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-cream text-olive">
      <LandingNavbar />

      <main>
        {/* Hero */}
        <section className="border-b border-olive/14 bg-cream-muted">
          <div className="mx-auto grid max-w-7xl items-center gap-12 px-4 py-16 sm:px-6 sm:py-24 lg:grid-cols-12 lg:gap-10 lg:px-8">
            <div className="lg:col-span-6">
              <span className="inline-flex items-center gap-2 rounded-md border border-olive/25 bg-sage/10 px-3 py-1 text-xs font-medium text-olive">
                <span className="h-2 w-2 rounded-full bg-sage" aria-hidden="true" />
                Your AI Career Companion. From Resume to Opportunity.
              </span>

              <h1 className="mt-6 text-4xl font-bold tracking-tight text-olive sm:text-5xl lg:text-[54px] lg:leading-[1.08]">
                Your Next Career Move Starts{" "}
                <span className="underline decoration-sage decoration-4 underline-offset-8">
                  With AI.
                </span>
              </h1>

              <p className="mt-5 max-w-xl text-base leading-relaxed text-olive/80 sm:text-lg">
                Analyze your resume, discover better job opportunities and prepare
                for interviews with your personal AI career companion.
              </p>

              <div className="mt-8 flex flex-wrap items-center gap-3">
                <Link
                  href="/dashboard/resume"
                  className="inline-flex h-11 items-center justify-center gap-2 rounded-lg bg-olive px-5 text-sm font-semibold text-cream transition-colors hover:bg-olive-soft"
                >
                  Analyze My Resume
                  <ArrowRight className="h-4 w-4" />
                </Link>
                <a
                  href="#features"
                  className="inline-flex h-11 items-center justify-center rounded-lg border border-olive/30 bg-cream-elevated px-5 text-sm font-semibold text-olive transition-colors hover:bg-sage/12"
                >
                  Explore Features
                </a>
              </div>

              <div className="mt-8 flex flex-wrap items-center gap-x-6 gap-y-2 text-xs text-olive/75">
                <span className="inline-flex items-center gap-1.5">
                  <CheckCircle2 className="h-3.5 w-3.5 text-olive" />
                  Structured ATS readiness checks
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <CheckCircle2 className="h-3.5 w-3.5 text-olive" />
                  Role-by-role skill gap tracking
                </span>
              </div>
            </div>

            {/* Dashboard preview panel */}
            <div className="lg:col-span-6">
              <div className="rounded-2xl border border-olive/16 bg-cream-elevated p-4 shadow-[0_20px_50px_rgba(61,74,50,0.12)] sm:p-5">
                <div className="flex items-center justify-between border-b border-olive/14 pb-3">
                  <div className="flex items-center gap-2">
                    <span className="h-2.5 w-2.5 rounded-full bg-sage/30" />
                    <span className="h-2.5 w-2.5 rounded-full bg-sage/50" />
                    <span className="h-2.5 w-2.5 rounded-full bg-sage" />
                  </div>
                  <span className="font-mono text-[11px] text-olive/68">
                    CareerPilot Workspace · Sample Preview
                  </span>
                </div>

                <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3">
                  <div className="rounded-xl border border-sage/35 bg-cream p-3.5">
                    <p className="text-[11px] font-semibold uppercase tracking-wider text-olive/75">
                      Resume Score
                    </p>
                    <p className="mt-1.5 text-2xl font-bold text-olive">
                      82/100
                    </p>
                    <span className="mt-1 inline-block rounded bg-sage px-1.5 py-0.5 text-[10px] font-semibold text-olive">
                      +6 pts sample
                    </span>
                  </div>
                  <div className="rounded-xl border border-olive/16 bg-cream p-3.5">
                    <p className="text-[11px] font-semibold uppercase tracking-wider text-olive/75">
                      Job Matches
                    </p>
                    <p className="mt-1.5 text-2xl font-bold text-olive">24</p>
                    <span className="mt-1 inline-block text-[10px] font-medium text-olive/70">
                      5 high-alignment
                    </span>
                  </div>
                  <div className="col-span-2 rounded-xl border border-olive/16 bg-cream p-3.5 sm:col-span-1">
                    <p className="text-[11px] font-semibold uppercase tracking-wider text-olive/75">
                      Skills Match
                    </p>
                    <p className="mt-1.5 text-2xl font-bold text-olive">78%</p>
                    <div className="mt-2 h-1.5 w-full rounded-full bg-sage/18">
                      <div className="h-1.5 w-[78%] rounded-full bg-sage" />
                    </div>
                  </div>
                </div>

                <div className="mt-3 rounded-xl border border-olive/16 bg-cream p-4">
                  <div className="flex items-center justify-between">
                    <p className="text-xs font-semibold text-olive">
                      Top Recommended Roles (Sample)
                    </p>
                    <span className="text-[11px] font-medium text-olive/70">
                      Match %
                    </span>
                  </div>
                  <div className="mt-3 space-y-2.5">
                    {[
                      { title: "Senior Frontend Engineer", company: "Northstar Cloud", match: 92 },
                      { title: "UI Platform Engineer", company: "Veridian Health", match: 88 },
                      { title: "Full-Stack Product Engineer", company: "Kestrel Finance", match: 84 },
                    ].map((item) => (
                      <div
                        key={item.title}
                        className="flex items-center justify-between gap-3 rounded-lg border border-olive/14 bg-cream-elevated px-3 py-2"
                      >
                        <div className="min-w-0">
                          <p className="truncate text-xs font-semibold text-olive">
                            {item.title}
                          </p>
                          <p className="text-[11px] text-olive/70">
                            {item.company}
                          </p>
                        </div>
                        <span className="shrink-0 rounded-md bg-sage px-2 py-0.5 text-[11px] font-bold text-olive">
                          {item.match}%
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Features */}
        <section id="features" className="py-20 sm:py-24">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <div className="max-w-2xl">
              <p className="text-xs font-bold uppercase tracking-wider text-olive/72">
                Platform Capabilities
              </p>
              <h2 className="mt-2 text-3xl font-bold tracking-tight text-olive sm:text-4xl">
                Everything you need from draft to offer.
              </h2>
              <p className="mt-3 text-base text-olive/78">
                A unified career workspace built to remove guesswork from resume
                reviews, job discovery, and interview readiness.
              </p>
            </div>

            <div className="mt-12 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
              {FEATURES.map((feature, idx) => {
                const Icon = feature.icon;
                return (
                  <div
                    key={feature.title}
                    className="rounded-xl border border-olive/16 bg-cream-elevated p-6 transition-colors hover:border-olive/40"
                  >
                    <span
                      className={`inline-flex h-10 w-10 items-center justify-center rounded-lg ${
                        idx === 0
                          ? "bg-olive text-cream"
                          : "border border-olive/22 bg-sage/10 text-olive"
                      }`}
                    >
                      <Icon className="h-5 w-5" />
                    </span>
                    <h3 className="mt-4 text-base font-semibold text-olive">
                      {feature.title}
                    </h3>
                    <p className="mt-2 text-sm leading-relaxed text-olive/76">
                      {feature.description}
                    </p>
                  </div>
                );
              })}
            </div>
          </div>
        </section>

        {/* How It Works */}
        <section
          id="how-it-works"
          className="border-y border-olive/14 bg-cream-muted py-20 sm:py-24"
        >
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <div className="max-w-2xl">
              <p className="text-xs font-bold uppercase tracking-wider text-olive/72">
                How It Works
              </p>
              <h2 className="mt-2 text-3xl font-bold tracking-tight text-olive sm:text-4xl">
                Four focused steps to move forward.
              </h2>
            </div>

            <div className="mt-12 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
              {STEPS.map((item) => {
                const Icon = item.icon;
                return (
                  <div
                    key={item.step}
                    className="flex flex-col rounded-xl border border-olive/16 bg-cream-elevated p-6"
                  >
                    <div className="flex items-center justify-between">
                      <span className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-olive/24 bg-sage/10 text-olive">
                        <Icon className="h-4 w-4" />
                      </span>
                      <span className="font-mono text-xs font-bold text-olive">
                        STEP {item.step}
                      </span>
                    </div>
                    <h3 className="mt-5 text-base font-semibold text-olive">
                      {item.title}
                    </h3>
                    <p className="mt-2 text-sm leading-relaxed text-olive/76">
                      {item.description}
                    </p>
                  </div>
                );
              })}
            </div>
          </div>
        </section>

        {/* Illustrative Statistics */}
        <section id="about" className="py-20 sm:py-24">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <div className="grid gap-10 lg:grid-cols-12 lg:items-center">
              <div className="lg:col-span-5">
                <p className="text-xs font-bold uppercase tracking-wider text-olive/72">
                  About CareerPilot AI
                </p>
                <h2 className="mt-2 text-3xl font-bold tracking-tight text-olive">
                  Built for clarity, not noisy job boards.
                </h2>
                <p className="mt-4 text-sm leading-relaxed text-olive/80 sm:text-base">
                  CareerPilot AI combines resume intelligence, structured skill gap
                  analysis, curated role matching, and interview preparation inside
                  one calm SaaS workspace.
                </p>
                <p className="mt-3 text-xs text-olive/68">
                  Note: Figures displayed alongside this preview are illustrative
                  sample metrics for product demonstration, not live company
                  results.
                </p>
              </div>

              <div className="grid grid-cols-2 gap-4 lg:col-span-7">
                {ILLUSTRATIVE_STATS.map((stat, idx) => (
                  <div
                    key={stat.label}
                    className={`rounded-xl border p-6 ${
                      idx === 0
                        ? "border-sage/40 bg-cream-elevated"
                        : "border-olive/16 bg-cream-elevated"
                    }`}
                  >
                    <p className="text-3xl font-bold tracking-tight text-olive sm:text-4xl">
                      {stat.value}
                    </p>
                    <p className="mt-1.5 text-sm text-olive">{stat.label}</p>
                    <span className="mt-2 inline-block rounded bg-sage/12 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-olive/80">
                      Illustrative Sample
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>

        {/* CTA */}
        <section className="pb-20 sm:pb-24">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <div className="flex flex-col items-start justify-between gap-6 rounded-2xl border border-olive/22 bg-cream-muted px-6 py-12 sm:px-12 lg:flex-row lg:items-center">
              <div className="max-w-xl">
                <h2 className="text-2xl font-bold tracking-tight text-olive sm:text-3xl">
                  Ready to Build Your Next Career Chapter?
                </h2>
                <p className="mt-2 text-sm text-olive/78 sm:text-base">
                  Explore the CareerPilot AI workspace to preview resume analysis,
                  job matching, and interview preparation workflows.
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-3 shrink-0">
                <Link
                  href="/dashboard"
                  className="inline-flex h-11 items-center justify-center gap-2 rounded-lg bg-olive px-5 text-sm font-semibold text-cream transition-colors hover:bg-olive-soft"
                >
                  Open Dashboard
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </div>
            </div>
          </div>
        </section>
      </main>

      {/* Footer */}
      <footer className="border-t border-olive/14 bg-cream-muted py-12">
        <div className="mx-auto grid max-w-7xl gap-8 px-4 sm:grid-cols-2 sm:px-6 lg:grid-cols-4 lg:px-8">
          <div>
            <BrandMark theme="light" />
            <p className="mt-3 text-sm text-olive/70">
              Your AI Career Companion. From Resume to Opportunity.
            </p>
          </div>

          <div>
            <h3 className="text-xs font-bold uppercase tracking-wider text-olive">
              Product
            </h3>
            <ul className="mt-3 space-y-2 text-sm text-olive/72">
              <li>
                <Link href="/dashboard/resume" className="hover:text-olive">
                  Resume Analyzer
                </Link>
              </li>
              <li>
                <Link href="/dashboard/jobs" className="hover:text-olive">
                  Job Matching
                </Link>
              </li>
              <li>
                <Link href="/dashboard/interview" className="hover:text-olive">
                  Interview Preparation
                </Link>
              </li>
              <li>
                <Link href="/dashboard/assistant" className="hover:text-olive">
                  AI Career Assistant
                </Link>
              </li>
            </ul>
          </div>

          <div>
            <h3 className="text-xs font-bold uppercase tracking-wider text-olive">
              Resources
            </h3>
            <ul className="mt-3 space-y-2 text-sm text-olive/72">
              <li>
                <a href="#features" className="hover:text-olive">
                  Capabilities
                </a>
              </li>
              <li>
                <a href="#how-it-works" className="hover:text-olive">
                  How It Works
                </a>
              </li>
              <li>
                <Link href="/dashboard" className="hover:text-olive">
                  Demo Workspace
                </Link>
              </li>
            </ul>
          </div>

          <div>
            <h3 className="text-xs font-bold uppercase tracking-wider text-olive">
              Company
            </h3>
            <ul className="mt-3 space-y-2 text-sm text-olive/72">
              <li>
                <a href="#about" className="hover:text-olive">
                  About CareerPilot AI
                </a>
              </li>
              <li>
                <Link href="/dashboard/settings" className="hover:text-olive">
                  Account & Privacy
                </Link>
              </li>
            </ul>
          </div>
        </div>

        <div className="mx-auto mt-10 flex max-w-7xl flex-col items-start justify-between gap-2 border-t border-olive/14 px-4 pt-6 text-xs text-olive/68 sm:flex-row sm:items-center sm:px-6 lg:px-8">
          <p>© 2026 CareerPilot AI. All rights reserved.</p>
          <p>UI preview with illustrative sample data.</p>
        </div>
      </footer>
    </div>
  );
}
