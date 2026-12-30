"use client";

import * as React from "react";
import Link from "next/link";
import { motion } from "framer-motion";
import {
  ArrowUpRight,
  Briefcase,
  CheckCircle2,
  Compass,
  FileSearch,
  MessageSquareText,
  Mic,
  Sparkles,
  Wand2,
} from "lucide-react";

const EASE = [0.22, 1, 0.36, 1] as const;

export function FeatureBentoSection() {
  return (
    <section
      id="features"
      className="relative overflow-hidden bg-cream py-20 sm:py-28"
    >
      <div
        aria-hidden="true"
        className="pointer-events-none absolute right-0 top-24 h-80 w-80 rounded-full bg-sage/14 blur-3xl"
      />

      <div className="relative mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <motion.div
          initial={{ opacity: 0, y: 18 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.35 }}
          transition={{ duration: 0.6, ease: EASE }}
          className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between"
        >
          <div className="max-w-2xl">
            <span className="inline-block font-mono text-[11px] font-bold uppercase tracking-[0.2em] text-olive/70">
              Platform Capabilities
            </span>
            <h2 className="mt-3 text-3xl font-extrabold tracking-[-0.03em] text-olive sm:text-4xl lg:text-[2.75rem]">
              Everything You Need to Move{" "}
              <span className="text-sage">Forward.</span>
            </h2>
          </div>
          <p className="max-w-md text-sm leading-relaxed text-olive/74 sm:text-[15px]">
            Six focused tools designed with editorial calm—replacing scattered
            spreadsheets, generic tips, and disconnected job boards.
          </p>
        </motion.div>

        {/* Asymmetric 12-Column Bento Grid */}
        <div className="mt-14 grid grid-cols-1 gap-5 lg:grid-cols-12">
          {/* A. AI Resume Intelligence (7 cols) */}
          <motion.article
            initial={{ opacity: 0, y: 22 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.25 }}
            transition={{ duration: 0.6, ease: EASE }}
            className="group relative flex flex-col justify-between overflow-hidden rounded-3xl border border-olive/16 bg-cream-elevated p-6 shadow-[0_12px_34px_rgba(61,74,50,0.06)] transition-all duration-300 hover:border-sage hover:shadow-[0_20px_50px_rgba(61,74,50,0.10)] sm:p-8 lg:col-span-7"
          >
            <div className="flex items-start justify-between gap-4">
              <div>
                <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-olive text-cream">
                  <FileSearch className="h-5 w-5" />
                </span>
                <h3 className="mt-4 text-xl font-bold tracking-tight text-olive">
                  AI Resume Intelligence
                </h3>
                <p className="mt-2 max-w-md text-sm leading-relaxed text-olive/74">
                  Evaluate formatting clarity, ATS structure, core skills, and
                  actionable strengths grounded directly in your uploaded resume.
                </p>
              </div>
              <Link
                href="/dashboard/resume"
                aria-label="Open Resume Intelligence"
                className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-olive/16 text-olive/75 transition-all group-hover:bg-sage/25 group-hover:text-olive"
              >
                <ArrowUpRight className="h-4 w-4" />
              </Link>
            </div>

            {/* Visual Preview */}
            <div className="mt-7 grid gap-4 rounded-2xl border border-olive/12 bg-cream p-4 sm:grid-cols-12 sm:items-center sm:p-5">
              <div className="flex items-center gap-4 sm:col-span-5">
                <div className="relative flex h-24 w-24 shrink-0 items-center justify-center">
                  <svg viewBox="0 0 100 100" className="h-full w-full -rotate-90">
                    <circle
                      cx="50"
                      cy="50"
                      r="40"
                      stroke="#3D4A32"
                      strokeOpacity="0.12"
                      strokeWidth="9"
                      fill="none"
                    />
                    <motion.circle
                      cx="50"
                      cy="50"
                      r="40"
                      stroke="#A3B18A"
                      strokeWidth="9"
                      strokeLinecap="round"
                      fill="none"
                      initial={{ pathLength: 0 }}
                      whileInView={{ pathLength: 0.78 }}
                      viewport={{ once: true, amount: 0.5 }}
                      transition={{ duration: 1.1, ease: EASE }}
                    />
                  </svg>
                  <div className="absolute inset-0 flex flex-col items-center justify-center">
                    <span className="text-lg font-extrabold text-olive">ATS</span>
                    <span className="text-[9px] font-semibold uppercase tracking-wider text-olive/60">
                      Preview
                    </span>
                  </div>
                </div>
                <div>
                  <p className="text-xs font-bold text-olive">Clarity Breakdown</p>
                  <p className="mt-1 text-[11px] leading-snug text-olive/66">
                    Illustrative section readiness visualization
                  </p>
                </div>
              </div>

              <div className="space-y-3 sm:col-span-7">
                {[
                  { label: "Structure & Readability", pct: "84%" },
                  { label: "Keyword Alignment", pct: "72%" },
                  { label: "Skill Extraction", pct: "90%" },
                ].map((bar, i) => (
                  <div key={bar.label}>
                    <div className="flex items-center justify-between text-[11px] font-medium text-olive/80">
                      <span>{bar.label}</span>
                      <span className="font-mono text-[10px] text-olive/58">
                        sample
                      </span>
                    </div>
                    <div className="mt-1 h-1.5 w-full overflow-hidden rounded-full bg-olive/10">
                      <motion.div
                        className="h-full rounded-full bg-sage"
                        initial={{ width: 0 }}
                        whileInView={{ width: bar.pct }}
                        viewport={{ once: true, amount: 0.5 }}
                        transition={{ duration: 0.85, ease: EASE, delay: i * 0.1 }}
                      />
                    </div>
                  </div>
                ))}
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {["TypeScript", "FastAPI", "PostgreSQL", "Cloud"].map((chip) => (
                    <span
                      key={chip}
                      className="rounded-md border border-olive/12 bg-sage/22 px-2 py-0.5 text-[10px] font-semibold text-olive"
                    >
                      {chip}
                    </span>
                  ))}
                </div>
              </div>
            </div>
          </motion.article>

          {/* B. Smart Job Discovery (5 cols) */}
          <motion.article
            initial={{ opacity: 0, y: 22 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.25 }}
            transition={{ duration: 0.6, ease: EASE, delay: 0.06 }}
            className="group relative flex flex-col justify-between overflow-hidden rounded-3xl border border-olive/16 bg-cream-muted/85 p-6 shadow-[0_12px_34px_rgba(61,74,50,0.06)] transition-all duration-300 hover:border-sage hover:shadow-[0_20px_50px_rgba(61,74,50,0.10)] sm:p-8 lg:col-span-5"
          >
            <div className="flex items-start justify-between gap-4">
              <div>
                <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl border border-olive/18 bg-sage/30 text-olive">
                  <Briefcase className="h-5 w-5" />
                </span>
                <h3 className="mt-4 text-xl font-bold tracking-tight text-olive">
                  Smart Job Discovery
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-olive/74">
                  Live opportunities surfaced across Youth4work and Jobicy,
                  ranked transparently by your resume&apos;s skill overlap.
                </p>
              </div>
              <Link
                href="/dashboard/jobs"
                aria-label="Open Job Discovery"
                className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-olive/16 text-olive/75 transition-all group-hover:bg-sage/30 group-hover:text-olive"
              >
                <ArrowUpRight className="h-4 w-4" />
              </Link>
            </div>

            <div className="mt-6 space-y-2.5">
              {[
                { role: "Full Stack Engineer", source: "Youth4work", fit: "High Fit", w: "86%" },
                { role: "Remote Frontend Dev", source: "Jobicy", fit: "Strong Fit", w: "78%" },
                { role: "Backend API Engineer", source: "Jobicy", fit: "Good Fit", w: "70%" },
              ].map((job, idx) => (
                <motion.div
                  key={job.role}
                  initial={{ opacity: 0, x: 14 }}
                  whileInView={{ opacity: 1, x: 0 }}
                  viewport={{ once: true, amount: 0.4 }}
                  transition={{ duration: 0.45, ease: EASE, delay: idx * 0.08 }}
                  className="rounded-2xl border border-olive/14 bg-cream-elevated p-3.5 transition-transform duration-200 hover:-translate-y-0.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="min-w-0">
                      <p className="truncate text-xs font-bold text-olive">
                        {job.role}
                      </p>
                      <p className="text-[10px] text-olive/60">
                        Source: {job.source} · Preview
                      </p>
                    </div>
                    <span className="shrink-0 rounded-full bg-sage/30 px-2 py-0.5 text-[10px] font-bold text-olive">
                      {job.fit}
                    </span>
                  </div>
                  <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-olive/10">
                    <motion.div
                      className="h-full rounded-full bg-olive/75"
                      initial={{ width: 0 }}
                      whileInView={{ width: job.w }}
                      viewport={{ once: true }}
                      transition={{ duration: 0.75, ease: EASE, delay: 0.15 + idx * 0.08 }}
                    />
                  </div>
                </motion.div>
              ))}
            </div>
          </motion.article>

          {/* C. Real-Time AI Interview (5 cols — Deep Olive Contrast Card) */}
          <motion.article
            initial={{ opacity: 0, y: 22 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.25 }}
            transition={{ duration: 0.6, ease: EASE }}
            className="group relative flex flex-col justify-between overflow-hidden rounded-3xl border border-olive-deep bg-olive p-6 text-cream shadow-[0_18px_48px_rgba(61,74,50,0.18)] sm:p-8 lg:col-span-5"
          >
            <div
              aria-hidden="true"
              className="pointer-events-none absolute -right-14 -top-14 h-44 w-44 rounded-full bg-sage/18 blur-2xl"
            />
            <div className="relative flex items-start justify-between gap-4">
              <div>
                <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-sage text-olive">
                  <Mic className="h-5 w-5" />
                </span>
                <h3 className="mt-4 text-xl font-bold tracking-tight text-cream">
                  Real-Time AI Interview
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-cream/76">
                  Voice-led practice sessions with adaptive follow-up questions
                  and structured answer evaluations.
                </p>
              </div>
              <Link
                href="/dashboard/interview"
                aria-label="Open AI Interview"
                className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-cream/20 text-cream/80 transition-all group-hover:bg-sage group-hover:text-olive"
              >
                <ArrowUpRight className="h-4 w-4" />
              </Link>
            </div>

            <div className="relative mt-6 rounded-2xl border border-cream/14 bg-olive-deep/85 p-4">
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold text-sage">
                  <span className="h-2 w-2 rounded-full bg-sage" />
                  Speaking Preview
                </span>
                <span className="font-mono text-[10px] text-cream/55">
                  Voice Mode
                </span>
              </div>
              <p className="mt-3 text-xs leading-relaxed text-cream/88">
                &ldquo;Walk me through an API bottleneck you diagnosed and how
                you validated the fix.&rdquo;
              </p>
              <div className="mt-4 flex h-6 items-end gap-1" aria-hidden="true">
                {[0.35, 0.75, 0.5, 0.95, 0.65, 0.85, 0.4, 0.9, 0.6, 0.75, 0.45, 0.8].map(
                  (h, i) => (
                    <span
                      key={i}
                      className="animate-voice-bar flex-1 rounded-full bg-sage"
                      style={{
                        height: `${h * 100}%`,
                        animationDelay: `${i * 0.07}s`,
                        animationDuration: `${0.75 + (i % 4) * 0.18}s`,
                      }}
                    />
                  )
                )}
              </div>
            </div>
          </motion.article>

          {/* D. AI Career Assistant (7 cols) */}
          <motion.article
            initial={{ opacity: 0, y: 22 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.25 }}
            transition={{ duration: 0.6, ease: EASE, delay: 0.06 }}
            className="group relative flex flex-col justify-between overflow-hidden rounded-3xl border border-olive/16 bg-cream-elevated p-6 shadow-[0_12px_34px_rgba(61,74,50,0.06)] transition-all duration-300 hover:border-sage hover:shadow-[0_20px_50px_rgba(61,74,50,0.10)] sm:p-8 lg:col-span-7"
          >
            <div className="flex items-start justify-between gap-4">
              <div>
                <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl border border-olive/18 bg-sage/25 text-olive">
                  <MessageSquareText className="h-5 w-5" />
                </span>
                <h3 className="mt-4 text-xl font-bold tracking-tight text-olive">
                  AI Career Assistant
                </h3>
                <p className="mt-2 max-w-md text-sm leading-relaxed text-olive/74">
                  Ask strategy questions grounded in your resume, skill gaps,
                  and target roles inside one context-aware conversation.
                </p>
              </div>
              <Link
                href="/dashboard/assistant"
                aria-label="Open AI Career Assistant"
                className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-olive/16 text-olive/75 transition-all group-hover:bg-sage/25 group-hover:text-olive"
              >
                <ArrowUpRight className="h-4 w-4" />
              </Link>
            </div>

            <div className="mt-6 space-y-3 rounded-2xl border border-olive/12 bg-cream p-4 sm:p-5">
              <div className="ml-auto max-w-[82%] rounded-2xl rounded-tr-sm bg-olive px-4 py-2.5 text-xs leading-relaxed text-cream">
                Which two skills should I strengthen before applying to backend
                product roles?
              </div>
              <div className="flex items-start gap-2.5">
                <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-sage text-olive">
                  <Sparkles className="h-3.5 w-3.5" />
                </span>
                <div className="max-w-[88%] rounded-2xl rounded-tl-sm border border-olive/14 bg-cream-elevated px-4 py-2.5 text-xs leading-relaxed text-olive/84">
                  <p>
                    Based on your profile, focus on{" "}
                    <strong className="font-semibold text-olive">
                      PostgreSQL indexing patterns
                    </strong>{" "}
                    and{" "}
                    <strong className="font-semibold text-olive">
                      async API error handling
                    </strong>{" "}
                    to sharpen your strongest project stories.
                  </p>
                  <div className="mt-2 flex items-center gap-1.5 text-[10px] font-medium text-olive/58">
                    <span className="inline-flex gap-1" aria-hidden="true">
                      <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-sage" />
                      <span
                        className="h-1.5 w-1.5 animate-pulse rounded-full bg-sage"
                        style={{ animationDelay: "180ms" }}
                      />
                      <span
                        className="h-1.5 w-1.5 animate-pulse rounded-full bg-sage"
                        style={{ animationDelay: "360ms" }}
                      />
                    </span>
                    Context-aware preview response
                  </div>
                </div>
              </div>
            </div>
          </motion.article>

          {/* E. Personalized Career Roadmap (6 cols) */}
          <motion.article
            initial={{ opacity: 0, y: 22 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.25 }}
            transition={{ duration: 0.6, ease: EASE }}
            className="group relative flex flex-col justify-between overflow-hidden rounded-3xl border border-olive/16 bg-cream-elevated p-6 shadow-[0_12px_34px_rgba(61,74,50,0.06)] transition-all duration-300 hover:border-sage hover:shadow-[0_20px_50px_rgba(61,74,50,0.10)] sm:p-8 lg:col-span-6"
          >
            <div className="flex items-start justify-between gap-4">
              <div>
                <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl border border-olive/18 bg-sage/25 text-olive">
                  <Compass className="h-5 w-5" />
                </span>
                <h3 className="mt-4 text-xl font-bold tracking-tight text-olive">
                  Personalized Career Roadmap
                </h3>
                <p className="mt-2 max-w-md text-sm leading-relaxed text-olive/74">
                  Organize learning milestones across fundamentals, core stack
                  depth, portfolio projects, and interview readiness.
                </p>
              </div>
              <a
                href="#career-roadmap"
                aria-label="Explore Career Roadmap Preview"
                className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-olive/16 text-olive/75 transition-all group-hover:bg-sage/25 group-hover:text-olive"
              >
                <ArrowUpRight className="h-4 w-4" />
              </a>
            </div>

            <div className="mt-6 grid grid-cols-3 gap-2.5">
              {[
                { phase: "Phase 01", label: "Core Foundations", done: true },
                { phase: "Phase 02", label: "Applied Projects", done: false },
                { phase: "Phase 03", label: "Interview Scope", done: false },
              ].map((node, i) => (
                <div
                  key={node.phase}
                  className={`rounded-2xl border p-3 ${
                    node.done
                      ? "border-sage bg-sage/22"
                      : "border-olive/14 bg-cream"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-[10px] font-bold text-olive/65">
                      {node.phase}
                    </span>
                    <CheckCircle2
                      className={`h-3.5 w-3.5 ${
                        node.done ? "text-olive" : "text-olive/28"
                      }`}
                    />
                  </div>
                  <p className="mt-2 text-[11px] font-bold leading-snug text-olive">
                    {node.label}
                  </p>
                  <div className="mt-2.5 h-1 w-full overflow-hidden rounded-full bg-olive/12">
                    <motion.div
                      className="h-full rounded-full bg-olive/70"
                      initial={{ width: 0 }}
                      whileInView={{ width: i === 0 ? "100%" : i === 1 ? "55%" : "22%" }}
                      viewport={{ once: true }}
                      transition={{ duration: 0.8, ease: EASE, delay: i * 0.12 }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </motion.article>

          {/* F. Resume Tailoring & ATS Draft (6 cols) */}
          <motion.article
            initial={{ opacity: 0, y: 22 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.25 }}
            transition={{ duration: 0.6, ease: EASE, delay: 0.06 }}
            className="group relative flex flex-col justify-between overflow-hidden rounded-3xl border border-olive/16 bg-cream-muted/85 p-6 shadow-[0_12px_34px_rgba(61,74,50,0.06)] transition-all duration-300 hover:border-sage hover:shadow-[0_20px_50px_rgba(61,74,50,0.10)] sm:p-8 lg:col-span-6"
          >
            <div className="flex items-start justify-between gap-4">
              <div>
                <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-olive text-sage">
                  <Wand2 className="h-5 w-5" />
                </span>
                <h3 className="mt-4 text-xl font-bold tracking-tight text-olive">
                  ATS Refinement Concept
                </h3>
                <p className="mt-2 max-w-md text-sm leading-relaxed text-olive/74">
                  Sharpen vague bullet points into clear, role-aligned phrasing
                  without fabricating tools, qualifications, or numbers.
                </p>
              </div>
              <Link
                href="/dashboard/resume"
                aria-label="Open Resume Analyzer"
                className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-olive/16 text-olive/75 transition-all group-hover:bg-sage/25 group-hover:text-olive"
              >
                <ArrowUpRight className="h-4 w-4" />
              </Link>
            </div>

            <div className="mt-6 grid gap-2.5 sm:grid-cols-2">
              <div className="rounded-2xl border border-olive/14 bg-cream-elevated/80 p-3.5">
                <span className="font-mono text-[10px] font-bold uppercase tracking-wider text-olive/52">
                  Before
                </span>
                <p className="mt-1.5 text-xs leading-relaxed text-olive/65 line-through decoration-olive/30">
                  &ldquo;Made a website using React and Node for users.&rdquo;
                </p>
              </div>
              <div className="rounded-2xl border border-sage bg-cream-elevated p-3.5 shadow-[0_6px_18px_rgba(61,74,50,0.06)]">
                <span className="font-mono text-[10px] font-bold uppercase tracking-wider text-olive">
                  Refined
                </span>
                <p className="mt-1.5 text-xs leading-relaxed text-olive">
                  &ldquo;Built a full-stack web app with React and Node.js,
                  connecting responsive UI flows to backend REST APIs.&rdquo;
                </p>
              </div>
            </div>
          </motion.article>
        </div>
      </div>
    </section>
  );
}
