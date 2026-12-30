"use client";

import * as React from "react";
import { motion } from "framer-motion";
import {
  Briefcase,
  CheckCircle2,
  Compass,
  FileText,
  Sparkles,
  TrendingUp,
} from "lucide-react";

const EASE = [0.22, 1, 0.36, 1] as const;

interface AuthVisualPanelProps {
  mode: "login" | "register";
}

function LoginOrbitalVisual() {
  return (
    <div
      className="relative mx-auto aspect-square w-full max-w-[330px] xl:max-w-[385px]"
      aria-hidden="true"
    >
      {/* Subtle soft glow */}
      <div className="pointer-events-none absolute -inset-4 rounded-full bg-sage/16 blur-3xl" />

      <svg viewBox="0 0 440 440" className="absolute inset-0 h-full w-full" fill="none">
        {/* Outer rotating orbital */}
        <motion.circle
          cx="220"
          cy="220"
          r="176"
          stroke="#A3B18A"
          strokeOpacity="0.26"
          strokeWidth="1.2"
          strokeDasharray="6 10"
          animate={{ rotate: 360 }}
          transition={{ duration: 68, repeat: Infinity, ease: "linear" }}
          style={{ originX: "220px", originY: "220px" }}
        />
        {/* Inner counter-rotating arc */}
        <motion.circle
          cx="220"
          cy="220"
          r="116"
          stroke="#F6F1E7"
          strokeOpacity="0.18"
          strokeWidth="1.3"
          strokeDasharray="90 36 44 28"
          animate={{ rotate: -360 }}
          transition={{ duration: 46, repeat: Infinity, ease: "linear" }}
          style={{ originX: "220px", originY: "220px" }}
        />

        {/* Orbiting beads */}
        <motion.g
          animate={{ rotate: 360 }}
          transition={{ duration: 30, repeat: Infinity, ease: "linear" }}
          style={{ originX: "220px", originY: "220px" }}
        >
          <circle cx="220" cy="44" r="4" fill="#A3B18A" />
          <circle cx="396" cy="220" r="3" fill="#F6F1E7" fillOpacity="0.65" />
        </motion.g>

        {/* Connector pulses */}
        {[
          "M95 100 Q150 150 185 185",
          "M345 110 Q290 152 255 185",
          "M98 334 Q152 288 188 255",
          "M342 332 Q288 286 254 254",
        ].map((d, i) => (
          <g key={d}>
            <path d={d} stroke="#F6F1E7" strokeOpacity="0.14" strokeWidth="1.2" />
            <motion.path
              d={d}
              stroke="#A3B18A"
              strokeWidth="2.2"
              strokeLinecap="round"
              initial={{ pathLength: 0.22, pathOffset: 0, opacity: 0.2 }}
              animate={{
                pathLength: 0.3,
                pathOffset: [0, 0.72],
                opacity: [0.18, 0.95, 0.18],
              }}
              transition={{
                duration: 3.4 + i * 0.45,
                repeat: Infinity,
                ease: "easeInOut",
                delay: i * 0.4,
              }}
            />
          </g>
        ))}
      </svg>

      {/* Central AI Intelligence Core */}
      <div className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2">
        <motion.div
          animate={{ scale: [1, 1.12, 1], opacity: [0.28, 0.55, 0.28] }}
          transition={{ duration: 4.2, repeat: Infinity, ease: "easeInOut" }}
          className="absolute -inset-6 rounded-full bg-sage/35 blur-md"
        />
        <motion.div
          animate={{ scale: [1, 1.03, 1] }}
          transition={{ duration: 3.6, repeat: Infinity, ease: "easeInOut" }}
          className="relative flex h-24 w-24 flex-col items-center justify-center rounded-full border-2 border-sage/80 bg-cream text-olive shadow-[0_20px_50px_rgba(0,0,0,0.32)]"
        >
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-olive text-sage">
            <Sparkles className="h-4.5 w-4.5" />
          </span>
          <span className="mt-1.5 font-mono text-[9px] font-extrabold uppercase tracking-[0.16em] text-olive">
            AI Core
          </span>
        </motion.div>
      </div>

      {/* Floating Resume Preview Card (Top Left) */}
      <motion.div
        animate={{ y: [0, -7, 0] }}
        transition={{ duration: 5.4, repeat: Infinity, ease: "easeInOut" }}
        className="absolute left-2 top-8 w-[152px] rounded-2xl border border-cream/20 bg-cream-elevated p-3 text-olive shadow-[0_18px_40px_rgba(0,0,0,0.28)]"
      >
        <div className="flex items-center gap-2">
          <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-sage/35 text-olive">
            <FileText className="h-3.5 w-3.5" />
          </span>
          <div>
            <p className="text-[11px] font-bold leading-tight">Resume</p>
            <p className="text-[9px] text-olive/60">Clarity parsed</p>
          </div>
        </div>
        <div className="mt-2.5 h-1.5 w-full overflow-hidden rounded-full bg-olive/10">
          <motion.div
            className="h-full rounded-full bg-sage"
            animate={{ width: ["42%", "88%", "74%", "88%"] }}
            transition={{ duration: 5.8, repeat: Infinity, ease: "easeInOut" }}
          />
        </div>
      </motion.div>

      {/* Floating Skill Indicators Card (Top Right) */}
      <motion.div
        animate={{ y: [0, 8, 0] }}
        transition={{ duration: 5.8, repeat: Infinity, ease: "easeInOut", delay: 0.6 }}
        className="absolute right-2 top-12 w-[148px] rounded-2xl border border-sage/35 bg-olive-deep/90 p-3 text-cream shadow-[0_18px_40px_rgba(0,0,0,0.28)] backdrop-blur-md"
      >
        <p className="font-mono text-[9px] font-bold uppercase tracking-[0.14em] text-sage">
          Skill Signals
        </p>
        <div className="mt-2 flex flex-wrap gap-1.5">
          {["React", "Python", "APIs"].map((skill) => (
            <span
              key={skill}
              className="rounded-md border border-sage/30 bg-sage/18 px-2 py-0.5 text-[10px] font-semibold text-cream"
            >
              {skill}
            </span>
          ))}
        </div>
      </motion.div>

      {/* Floating Job Match Card (Bottom Left) */}
      <motion.div
        animate={{ y: [0, -6, 0] }}
        transition={{ duration: 6.1, repeat: Infinity, ease: "easeInOut", delay: 1.0 }}
        className="absolute bottom-10 left-2 w-[156px] rounded-2xl border border-sage/45 bg-cream-elevated p-3 text-olive shadow-[0_18px_40px_rgba(0,0,0,0.28)]"
      >
        <div className="flex items-center justify-between">
          <span className="inline-flex items-center gap-1.5 text-[11px] font-bold">
            <Briefcase className="h-3.5 w-3.5 text-olive/80" />
            Job Match
          </span>
          <span className="rounded bg-sage/35 px-1.5 py-0.5 font-mono text-[9px] font-bold">
            Live
          </span>
        </div>
        <p className="mt-1.5 text-[10px] text-olive/64">
          Youth4work · Jobicy
        </p>
        <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-olive/10">
          <motion.div
            className="h-full rounded-full bg-olive"
            animate={{ width: ["50%", "84%", "68%", "84%"] }}
            transition={{ duration: 5.5, repeat: Infinity, ease: "easeInOut" }}
          />
        </div>
      </motion.div>

      {/* Floating Career Growth Card (Bottom Right) */}
      <motion.div
        animate={{ y: [0, 6, 0] }}
        transition={{ duration: 5.6, repeat: Infinity, ease: "easeInOut", delay: 1.2 }}
        className="absolute bottom-8 right-2 w-[150px] rounded-2xl border border-cream/18 bg-olive-deep/92 p-3 text-cream shadow-[0_18px_40px_rgba(0,0,0,0.28)]"
      >
        <div className="flex items-center justify-between">
          <span className="text-[11px] font-bold">Growth Path</span>
          <TrendingUp className="h-3.5 w-3.5 text-sage" />
        </div>
        <div className="mt-2.5 flex items-center gap-1">
          <span className="h-2 w-2 rounded-full bg-sage" />
          <span className="h-0.5 flex-1 bg-sage" />
          <span className="h-2 w-2 rounded-full bg-sage/75" />
          <span className="h-0.5 flex-1 bg-cream/25" />
          <span className="h-2 w-2 rounded-full border border-sage bg-olive" />
        </div>
        <p className="mt-2 text-[9px] text-cream/65">Guided milestones</p>
      </motion.div>
    </div>
  );
}

const REGISTER_STEPS = [
  {
    icon: FileText,
    label: "Resume Document",
    detail: "Upload PDF or DOCX securely",
  },
  {
    icon: Sparkles,
    label: "AI Skill Analysis",
    detail: "Identify strengths & missing gaps",
  },
  {
    icon: Briefcase,
    label: "Job Opportunities",
    detail: "Live skill-aligned role matching",
  },
  {
    icon: Compass,
    label: "Career Roadmap",
    detail: "Focused steps toward growth",
  },
  {
    icon: TrendingUp,
    label: "Growth Milestones",
    detail: "Interview prep & steady progress",
  },
];

function RegisterJourneyVisual() {
  return (
    <div className="relative mx-auto w-full max-w-[390px]" aria-hidden="true">
      {/* Vertical connecting rail */}
      <div className="absolute bottom-5 left-5 top-5 w-px bg-cream/18" />
      <motion.div
        className="absolute bottom-5 left-5 top-5 w-[2px] origin-top bg-sage"
        initial={{ scaleY: 0 }}
        animate={{ scaleY: 1 }}
        transition={{ duration: 1.4, ease: EASE }}
      />

      <div className="space-y-2.5">
        {REGISTER_STEPS.map((step, idx) => {
          const Icon = step.icon;
          return (
            <motion.div
              key={step.label}
              initial={{ opacity: 0, x: 16 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ duration: 0.5, ease: EASE, delay: 0.12 + idx * 0.09 }}
              className="relative flex items-center gap-3.5 rounded-2xl border border-cream/14 bg-olive-deep/65 p-2.5 pl-3 backdrop-blur-sm"
            >
              <span className="relative z-10 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border border-sage/45 bg-sage text-olive shadow-[0_6px_16px_rgba(0,0,0,0.22)]">
                <Icon className="h-3.5 w-3.5" />
              </span>
              <div className="min-w-0 flex-1">
                <p className="text-[13px] font-bold leading-tight text-cream">{step.label}</p>
                <p className="text-[10.5px] text-cream/68">{step.detail}</p>
              </div>
              <CheckCircle2 className="h-4 w-4 shrink-0 text-sage/85" />
            </motion.div>
          );
        })}
      </div>
    </div>
  );
}

export function AuthVisualPanel({ mode }: AuthVisualPanelProps) {
  const isLogin = mode === "login";

  return (
    <aside className="relative hidden overflow-hidden bg-olive text-cream lg:col-span-6 lg:flex lg:h-full lg:flex-col lg:justify-between lg:px-10 lg:py-7 xl:px-14 xl:py-9">
      {/* Organic soft background geometry strictly in brand tones */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -right-28 -top-24 h-96 w-96 rounded-[58%_42%_54%_46%/44%_62%_38%_56%] bg-sage/14 blur-3xl"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -bottom-24 -left-20 h-80 w-80 rounded-full bg-olive-deep/90 blur-2xl"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 opacity-35"
        style={{
          backgroundImage:
            "radial-gradient(rgba(246, 241, 231, 0.16) 1px, transparent 1px)",
          backgroundSize: "26px 26px",
        }}
      />

      {/* Top badge */}
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, ease: EASE }}
        className="relative flex items-center justify-between"
      >
        <span className="inline-flex items-center gap-2 rounded-full border border-sage/35 bg-olive-deep/65 px-3.5 py-1 text-[11px] font-bold uppercase tracking-[0.16em] text-sage">
          <span className="h-2 w-2 rounded-full bg-sage" />
          {isLogin ? "AI Career Intelligence" : "Resume to Opportunity"}
        </span>
        <span className="font-mono text-[11px] text-cream/55">
          CareerPilot AI
        </span>
      </motion.div>

      {/* Center Animated Illustration */}
      <div className="relative my-3 flex flex-1 items-center justify-center">
        {isLogin ? <LoginOrbitalVisual /> : <RegisterJourneyVisual />}
      </div>

      {/* Bottom Copy */}
      <motion.div
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.6, ease: EASE, delay: 0.2 }}
        className="relative max-w-md"
      >
        <h2 className="text-2xl font-extrabold leading-[1.12] tracking-[-0.03em] text-cream xl:text-[2rem]">
          {isLogin ? (
            <>
              Your Career, Powered by{" "}
              <span className="text-sage">Intelligence.</span>
            </>
          ) : (
            <>
              Your Potential Has{" "}
              <span className="text-sage">No Limits.</span>
            </>
          )}
        </h2>
        <p className="mt-2 text-[13px] leading-relaxed text-cream/74">
          {isLogin
            ? "Discover your strengths, unlock opportunities and prepare for your next big move."
            : "Connect your resume, live job discovery, and voice-led interview prep inside one calm workspace."}
        </p>
      </motion.div>
    </aside>
  );
}
