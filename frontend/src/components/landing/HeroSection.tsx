"use client";

import * as React from "react";
import Link from "next/link";
import { motion } from "framer-motion";
import {
  ArrowRight,
  Briefcase,
  Compass,
  FileText,
  Mic,
  Sparkles,
  TrendingUp,
} from "lucide-react";

const EASE = [0.22, 1, 0.36, 1] as const;

const FLOW_LABELS = [
  "Resume",
  "Skills",
  "AI Intelligence",
  "Job Match",
  "Career Growth",
];

function HeroIntelligenceVisual() {
  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.94 }}
      animate={{ opacity: 1, scale: 1 }}
      transition={{ duration: 0.85, ease: EASE, delay: 0.12 }}
      className="relative mx-auto w-full max-w-[560px]"
      aria-label="Animated AI career intelligence flow connecting resume, skills, job match, voice interview, and career roadmap"
    >
      {/* Organic soft background aura strictly in Sage & Cream tones */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -inset-6 rounded-[44%_56%_52%_48%/46%_42%_58%_54%] bg-sage/20 blur-3xl"
      />

      <div className="relative aspect-square w-full overflow-hidden rounded-[2rem] border border-olive/16 bg-cream-elevated/90 shadow-[0_28px_80px_rgba(61,74,50,0.12)] backdrop-blur-sm">
        {/* Subtle editorial dot matrix background */}
        <div
          aria-hidden="true"
          className="absolute inset-0 opacity-60"
          style={{
            backgroundImage:
              "radial-gradient(rgba(61, 74, 50, 0.14) 1px, transparent 1px)",
            backgroundSize: "24px 24px",
          }}
        />

        {/* Animated Orbital Rings & Connection Paths SVG */}
        <svg
          viewBox="0 0 500 500"
          className="absolute inset-0 h-full w-full"
          fill="none"
          aria-hidden="true"
        >
          {/* Outer slow dashed orbital */}
          <motion.circle
            cx="250"
            cy="250"
            r="192"
            stroke="#3D4A32"
            strokeOpacity="0.14"
            strokeWidth="1"
            strokeDasharray="6 10"
            animate={{ rotate: 360 }}
            transition={{ duration: 72, repeat: Infinity, ease: "linear" }}
            style={{ originX: "250px", originY: "250px" }}
          />
          {/* Inner counter-rotating arc ring */}
          <motion.circle
            cx="250"
            cy="250"
            r="128"
            stroke="#A3B18A"
            strokeOpacity="0.65"
            strokeWidth="1.4"
            strokeDasharray="110 42 50 38"
            animate={{ rotate: -360 }}
            transition={{ duration: 48, repeat: Infinity, ease: "linear" }}
            style={{ originX: "250px", originY: "250px" }}
          />

          {/* Orbiting subtle satellite beads */}
          <motion.g
            animate={{ rotate: 360 }}
            transition={{ duration: 28, repeat: Infinity, ease: "linear" }}
            style={{ originX: "250px", originY: "250px" }}
          >
            <circle cx="250" cy="58" r="4" fill="#A3B18A" />
            <circle cx="442" cy="250" r="3.5" fill="#3D4A32" fillOpacity="0.45" />
          </motion.g>

          {/* Curved neural connector lines from peripheral nodes to central core */}
          {[
            "M110 105 Q175 155 215 215",
            "M395 110 Q330 165 285 215",
            "M100 330 Q175 305 212 272",
            "M405 322 Q335 298 288 272",
            "M250 422 Q250 355 250 296",
          ].map((d, i) => (
            <g key={d}>
              <path
                d={d}
                stroke="#3D4A32"
                strokeOpacity="0.16"
                strokeWidth="1.2"
              />
              <motion.path
                d={d}
                stroke="#A3B18A"
                strokeWidth="2.2"
                strokeLinecap="round"
                initial={{ pathLength: 0.2, pathOffset: 0, opacity: 0.2 }}
                animate={{ pathLength: 0.28, pathOffset: [0, 0.78], opacity: [0.15, 0.95, 0.15] }}
                transition={{
                  duration: 3.6 + i * 0.4,
                  repeat: Infinity,
                  repeatDelay: 0.5,
                  ease: "easeInOut",
                  delay: i * 0.35,
                }}
              />
            </g>
          ))}
        </svg>

        {/* Central CareerPilot AI Core */}
        <div className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2">
          <motion.div
            animate={{ scale: [1, 1.07, 1], opacity: [0.35, 0.65, 0.35] }}
            transition={{ duration: 4, repeat: Infinity, ease: "easeInOut" }}
            className="absolute -inset-6 rounded-full bg-sage/35 blur-md"
            aria-hidden="true"
          />
          <motion.div
            animate={{ scale: [1, 1.03, 1] }}
            transition={{ duration: 3.6, repeat: Infinity, ease: "easeInOut" }}
            className="relative flex h-28 w-28 flex-col items-center justify-center rounded-full border-2 border-sage/70 bg-olive text-cream shadow-[0_18px_40px_rgba(61,74,50,0.28)] sm:h-32 sm:w-32"
          >
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-sage text-olive shadow-inner">
              <Sparkles className="h-5 w-5" />
            </div>
            <span className="mt-2 text-[11px] font-bold tracking-wide text-cream">
              CareerPilot
            </span>
            <span className="font-mono text-[9px] uppercase tracking-[0.18em] text-sage">
              AI Core
            </span>
          </motion.div>
        </div>

        {/* Floating Node 1: Resume Document (Top Left) */}
        <motion.div
          animate={{ y: [0, -7, 0] }}
          transition={{ duration: 5.2, repeat: Infinity, ease: "easeInOut" }}
          className="absolute left-4 top-6 w-[148px] rounded-2xl border border-olive/18 bg-cream-elevated p-3 shadow-[0_12px_30px_rgba(61,74,50,0.10)] sm:left-6 sm:top-7 sm:w-[162px]"
        >
          <div className="flex items-center gap-2">
            <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-sage/25 text-olive">
              <FileText className="h-3.5 w-3.5" />
            </span>
            <div className="min-w-0">
              <p className="truncate text-[11px] font-bold text-olive">Resume</p>
              <p className="text-[9px] text-olive/60">Structure parsed</p>
            </div>
          </div>
          <div className="mt-2.5 space-y-1.5">
            <div className="h-1.5 w-full overflow-hidden rounded-full bg-sage/20">
              <motion.div
                className="h-full rounded-full bg-olive/70"
                initial={{ width: "35%" }}
                animate={{ width: ["35%", "86%", "72%", "86%"] }}
                transition={{ duration: 6, repeat: Infinity, ease: "easeInOut" }}
              />
            </div>
            <div className="flex gap-1">
              <span className="h-1.5 w-8 rounded-full bg-sage/55" />
              <span className="h-1.5 w-12 rounded-full bg-olive/15" />
              <span className="h-1.5 w-5 rounded-full bg-sage/40" />
            </div>
          </div>
        </motion.div>

        {/* Floating Node 2: Skill Signals (Top Right) */}
        <motion.div
          animate={{ y: [0, 8, 0] }}
          transition={{ duration: 5.8, repeat: Infinity, ease: "easeInOut", delay: 0.6 }}
          className="absolute right-4 top-8 w-[150px] rounded-2xl border border-olive/18 bg-cream-elevated p-3 shadow-[0_12px_30px_rgba(61,74,50,0.10)] sm:right-6 sm:top-10 sm:w-[162px]"
        >
          <p className="text-[10px] font-bold uppercase tracking-[0.14em] text-olive/65">
            Skill Signals
          </p>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {["React", "Python", "System Design", "APIs"].map((skill, idx) => (
              <motion.span
                key={skill}
                animate={{
                  backgroundColor:
                    idx % 2 === 0
                      ? ["rgba(163,177,138,0.22)", "rgba(163,177,138,0.52)", "rgba(163,177,138,0.22)"]
                      : ["rgba(61,74,50,0.08)", "rgba(163,177,138,0.34)", "rgba(61,74,50,0.08)"],
                }}
                transition={{
                  duration: 3.8,
                  repeat: Infinity,
                  delay: idx * 0.55,
                  ease: "easeInOut",
                }}
                className="rounded-md border border-olive/14 px-2 py-0.5 text-[10px] font-semibold text-olive"
              >
                {skill}
              </motion.span>
            ))}
          </div>
        </motion.div>

        {/* Floating Node 3: Job Match Indicator (Mid-Bottom Left) */}
        <motion.div
          animate={{ y: [0, -6, 0] }}
          transition={{ duration: 6.1, repeat: Infinity, ease: "easeInOut", delay: 1.1 }}
          className="absolute bottom-[106px] left-3 w-[150px] rounded-2xl border border-sage/55 bg-cream-elevated p-3 shadow-[0_14px_34px_rgba(61,74,50,0.12)] sm:bottom-[112px] sm:left-5 sm:w-[166px]"
        >
          <div className="flex items-center justify-between gap-1">
            <span className="inline-flex items-center gap-1.5 text-[11px] font-bold text-olive">
              <Briefcase className="h-3.5 w-3.5 text-olive/80" />
              Job Match
            </span>
            <span className="rounded-md bg-sage/35 px-1.5 py-0.5 font-mono text-[9px] font-bold text-olive">
              Sample
            </span>
          </div>
          <p className="mt-1.5 text-[10px] text-olive/68">
            Role & skill alignment
          </p>
          <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-olive/10">
            <motion.div
              className="h-full rounded-full bg-sage"
              animate={{ width: ["48%", "82%", "74%", "82%"] }}
              transition={{ duration: 5.5, repeat: Infinity, ease: "easeInOut" }}
            />
          </div>
        </motion.div>

        {/* Floating Node 4: Voice AI Interview (Mid-Bottom Right) */}
        <motion.div
          animate={{ y: [0, 7, 0] }}
          transition={{ duration: 5.4, repeat: Infinity, ease: "easeInOut", delay: 0.9 }}
          className="absolute bottom-[110px] right-3 w-[144px] rounded-2xl border border-olive/20 bg-olive p-3 text-cream shadow-[0_14px_34px_rgba(61,74,50,0.22)] sm:bottom-[116px] sm:right-5 sm:w-[158px]"
        >
          <div className="flex items-center gap-2">
            <span className="flex h-6 w-6 items-center justify-center rounded-full bg-sage text-olive">
              <Mic className="h-3 w-3" />
            </span>
            <span className="text-[11px] font-semibold text-cream">
              AI Interview
            </span>
          </div>
          <div className="mt-2.5 flex h-5 items-end gap-1" aria-hidden="true">
            {[0.4, 0.9, 0.6, 1, 0.5, 0.85, 0.45, 0.75, 0.55].map((h, i) => (
              <span
                key={i}
                className="animate-voice-bar flex-1 rounded-full bg-sage"
                style={{
                  height: `${h * 100}%`,
                  animationDelay: `${i * 0.08}s`,
                  animationDuration: `${0.8 + (i % 3) * 0.22}s`,
                }}
              />
            ))}
          </div>
        </motion.div>

        {/* Floating Node 5: Career Roadmap (Bottom Center) */}
        <motion.div
          animate={{ y: [0, -5, 0] }}
          transition={{ duration: 5.7, repeat: Infinity, ease: "easeInOut", delay: 1.4 }}
          className="absolute bottom-4 left-1/2 flex w-[228px] -translate-x-1/2 items-center justify-between gap-2.5 rounded-2xl border border-olive/18 bg-cream-elevated px-3.5 py-2.5 shadow-[0_12px_30px_rgba(61,74,50,0.12)] sm:bottom-5 sm:w-[258px]"
        >
          <div className="flex items-center gap-2">
            <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-olive text-sage">
              <Compass className="h-3.5 w-3.5" />
            </span>
            <div>
              <p className="text-[11px] font-bold leading-tight text-olive">
                Career Growth
              </p>
              <p className="text-[9px] text-olive/60">Guided milestones</p>
            </div>
          </div>
          <div className="flex items-center gap-1" aria-hidden="true">
            <span className="h-2 w-2 rounded-full bg-olive" />
            <span className="h-0.5 w-3 bg-sage" />
            <span className="h-2 w-2 rounded-full bg-sage" />
            <span className="h-0.5 w-3 bg-olive/20" />
            <TrendingUp className="h-3.5 w-3.5 text-olive/75" />
          </div>
        </motion.div>
      </div>

      {/* Subtle bottom pipeline caption */}
      <div className="mt-4 flex flex-wrap items-center justify-center gap-x-2 gap-y-1 text-[11px] font-medium text-olive/62">
        {FLOW_LABELS.map((label, idx) => (
          <React.Fragment key={label}>
            <span>{label}</span>
            {idx < FLOW_LABELS.length - 1 && (
              <span className="text-sage" aria-hidden="true">
                →
              </span>
            )}
          </React.Fragment>
        ))}
      </div>
    </motion.div>
  );
}

export function HeroSection() {
  return (
    <section
      id="home"
      className="relative overflow-hidden bg-cream pb-16 pt-28 sm:pb-24 sm:pt-36 lg:pb-28 lg:pt-40"
    >
      {/* Subtle asymmetric organic background shapes strictly using brand tints */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -right-28 -top-24 h-[460px] w-[460px] rounded-[58%_42%_48%_52%/54%_60%_40%_46%] bg-sage/18 blur-2xl"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -left-32 bottom-0 h-[360px] w-[360px] rounded-[46%_54%_62%_38%/42%_48%_52%_58%] bg-cream-muted blur-2xl"
      />

      <div className="relative mx-auto grid max-w-7xl items-center gap-14 px-4 sm:px-6 lg:grid-cols-12 lg:gap-10 lg:px-8">
        {/* Left Editorial Column */}
        <div className="lg:col-span-6">
          <motion.div
            initial={{ opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.55, ease: EASE }}
            className="inline-flex items-center gap-2 rounded-full border border-olive/18 bg-cream-elevated/85 px-3.5 py-1.5 shadow-[0_4px_14px_rgba(61,74,50,0.05)] backdrop-blur-sm"
          >
            <span className="relative flex h-2 w-2" aria-hidden="true">
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-sage opacity-75" />
              <span className="relative inline-flex h-2 w-2 rounded-full bg-sage" />
            </span>
            <span className="text-[11px] font-bold uppercase tracking-[0.14em] text-olive/85">
              Your AI-Powered Career Companion
            </span>
          </motion.div>

          <motion.h1
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.65, ease: EASE, delay: 0.08 }}
            className="mt-7 text-[2.65rem] font-extrabold leading-[1.03] tracking-[-0.035em] text-olive sm:text-6xl lg:text-[4.15rem]"
          >
            Your Potential.
            <br />
            Our{" "}
            <span className="relative inline-block text-sage">
              Intelligence.
              <svg
                viewBox="0 0 280 18"
                className="pointer-events-none absolute -bottom-1 left-0 w-full overflow-visible"
                fill="none"
                aria-hidden="true"
              >
                <motion.path
                  d="M3 13 C 68 3, 185 2, 277 11"
                  stroke="#A3B18A"
                  strokeWidth="4"
                  strokeLinecap="round"
                  initial={{ pathLength: 0 }}
                  animate={{ pathLength: 1 }}
                  transition={{ duration: 0.9, ease: EASE, delay: 0.45 }}
                />
              </svg>
            </span>
            <br />
            Your Next{" "}
            <span className="text-olive-soft">Move.</span>
          </motion.h1>

          <motion.p
            initial={{ opacity: 0, y: 18 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.65, ease: EASE, delay: 0.16 }}
            className="mt-6 max-w-lg text-base leading-relaxed text-olive/78 sm:text-[17px]"
          >
            From resume analysis to your next interview, build a smarter path to
            your dream career with AI that understands your potential.
          </motion.p>

          <motion.div
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.65, ease: EASE, delay: 0.24 }}
            className="mt-9 flex flex-wrap items-center gap-3.5"
          >
            <Link
              href="/register"
              className="group inline-flex h-12 items-center justify-center gap-2 rounded-xl bg-olive px-6 text-sm font-semibold text-cream shadow-[0_10px_28px_rgba(61,74,50,0.20)] transition-all duration-200 hover:-translate-y-0.5 hover:bg-olive-soft hover:shadow-[0_14px_34px_rgba(61,74,50,0.26)]"
            >
              Explore CareerPilot
              <ArrowRight className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-1" />
            </Link>
            <Link
              href="/dashboard/interview"
              className="inline-flex h-12 items-center justify-center gap-2 rounded-xl border border-olive/24 bg-cream-elevated px-6 text-sm font-semibold text-olive transition-all duration-200 hover:-translate-y-0.5 hover:border-olive/45 hover:bg-sage/18"
            >
              <Mic className="h-4 w-4 text-olive/80" />
              Discover AI Interview
            </Link>
          </motion.div>

          {/* Subtle editorial capabilities line — no invented metrics */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.65, delay: 0.36 }}
            className="mt-10 grid max-w-md grid-cols-3 gap-4 border-t border-olive/14 pt-6"
          >
            {[
              { title: "Resume", note: "Grounded ATS review" },
              { title: "Matching", note: "Youth4work & Jobicy" },
              { title: "Voice AI", note: "Role-tailored prep" },
            ].map((item) => (
              <div key={item.title}>
                <p className="text-xs font-bold text-olive">{item.title}</p>
                <p className="mt-0.5 text-[11px] leading-snug text-olive/62">
                  {item.note}
                </p>
              </div>
            ))}
          </motion.div>
        </div>

        {/* Right Original Animated Visual Column */}
        <div className="lg:col-span-6">
          <HeroIntelligenceVisual />
        </div>
      </div>
    </section>
  );
}
