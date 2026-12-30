"use client";

import * as React from "react";
import Link from "next/link";
import { motion } from "framer-motion";
import {
  ArrowRight,
  BrainCircuit,
  Briefcase,
  ShieldCheck,
  TrendingUp,
  Upload,
} from "lucide-react";

const EASE = [0.22, 1, 0.36, 1] as const;

const STEPS = [
  {
    step: "01",
    icon: Upload,
    title: "Upload Your Resume",
    description:
      "Start with your existing PDF or DOCX resume to create a clear, structured baseline profile.",
  },
  {
    step: "02",
    icon: BrainCircuit,
    title: "Let AI Understand Your Skills",
    description:
      "Review extracted capabilities, ATS readability signals, and priority gaps grounded in your text.",
  },
  {
    step: "03",
    icon: Briefcase,
    title: "Discover Personalized Opportunities",
    description:
      "Explore matching roles with transparent skill overlap across live job discovery providers.",
  },
  {
    step: "04",
    icon: TrendingUp,
    title: "Improve and Grow with AI",
    description:
      "Refine your positioning, practice voice-led interviews, and move deliberately toward your goals.",
  },
];

const PRINCIPLES = [
  {
    title: "Grounded in Your Reality",
    description:
      "Every analysis, match explanation, and refinement starts from your actual resume—never invented achievements.",
  },
  {
    title: "Calm, Focused Workspace",
    description:
      "One coherent system combining analysis, job discovery, interviews, and guidance without distracting clutter.",
  },
  {
    title: "Privacy-Respecting Design",
    description:
      "Your career data stays scoped to your account, and camera/microphone access is strictly permission-based.",
  },
];

export function HowItWorksSection() {
  return (
    <>
      <section
        id="how-it-works"
        className="relative overflow-hidden border-y border-olive/12 bg-cream-muted/70 py-20 sm:py-28"
      >
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <motion.div
            initial={{ opacity: 0, y: 18 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.35 }}
            transition={{ duration: 0.6, ease: EASE }}
            className="mx-auto max-w-2xl text-center"
          >
            <span className="inline-block font-mono text-[11px] font-bold uppercase tracking-[0.2em] text-olive/70">
              How It Works
            </span>
            <h2 className="mt-3 text-3xl font-extrabold tracking-[-0.03em] text-olive sm:text-4xl lg:text-[2.75rem]">
              Four Calm Steps From Draft to{" "}
              <span className="text-sage">Ready.</span>
            </h2>
          </motion.div>

          <div className="relative mt-16">
            {/* Animated horizontal connecting line (desktop) */}
            <div
              aria-hidden="true"
              className="absolute left-10 right-10 top-12 hidden h-px bg-olive/14 lg:block"
            />
            <motion.div
              aria-hidden="true"
              className="absolute left-10 right-10 top-12 hidden h-[2px] origin-left bg-sage lg:block"
              initial={{ scaleX: 0 }}
              whileInView={{ scaleX: 1 }}
              viewport={{ once: true, amount: 0.45 }}
              transition={{ duration: 1.15, ease: EASE }}
            />

            <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
              {STEPS.map((item, idx) => {
                const Icon = item.icon;
                return (
                  <motion.div
                    key={item.step}
                    initial={{ opacity: 0, y: 22 }}
                    whileInView={{ opacity: 1, y: 0 }}
                    viewport={{ once: true, amount: 0.3 }}
                    transition={{
                      duration: 0.55,
                      ease: EASE,
                      delay: idx * 0.08,
                    }}
                    className="group relative flex flex-col rounded-3xl border border-olive/16 bg-cream-elevated p-6 shadow-[0_10px_28px_rgba(61,74,50,0.05)] transition-all duration-300 hover:-translate-y-1 hover:border-sage hover:shadow-[0_18px_40px_rgba(61,74,50,0.10)]"
                  >
                    <div className="flex items-center justify-between">
                      <span className="relative z-10 inline-flex h-12 w-12 items-center justify-center rounded-2xl border border-olive/18 bg-sage/30 text-olive transition-colors group-hover:bg-olive group-hover:text-sage">
                        <Icon className="h-5 w-5" />
                      </span>
                      <span className="font-mono text-xs font-extrabold tracking-widest text-olive/42">
                        {item.step}
                      </span>
                    </div>

                    <h3 className="mt-6 text-base font-bold tracking-tight text-olive">
                      {item.title}
                    </h3>
                    <p className="mt-2 text-sm leading-relaxed text-olive/72">
                      {item.description}
                    </p>
                  </motion.div>
                );
              })}
            </div>
          </div>
        </div>
      </section>

      {/* About Philosophy Band (zero fake stats) */}
      <section id="about" className="relative bg-cream py-20 sm:py-24">
        <div className="mx-auto grid max-w-7xl gap-12 px-4 sm:px-6 lg:grid-cols-12 lg:items-start lg:px-8">
          <motion.div
            initial={{ opacity: 0, y: 18 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.35 }}
            transition={{ duration: 0.6, ease: EASE }}
            className="lg:col-span-5"
          >
            <span className="inline-flex items-center gap-2 font-mono text-[11px] font-bold uppercase tracking-[0.2em] text-olive/70">
              <ShieldCheck className="h-3.5 w-3.5 text-sage" />
              About CareerPilot AI
            </span>
            <h2 className="mt-3 text-3xl font-extrabold tracking-[-0.03em] text-olive sm:text-4xl">
              Built for clarity, not noisy job boards.
            </h2>
            <p className="mt-4 text-sm leading-relaxed text-olive/76 sm:text-base">
              Job searching often feels fragmented—one tool to review a resume,
              dozens of tabs to compare roles, and guesswork before every
              interview. CareerPilot AI brings those decisions into one calm,
              intelligent companion.
            </p>
            <Link
              href="/register"
              className="group mt-6 inline-flex items-center gap-2 text-sm font-bold text-olive underline decoration-sage decoration-2 underline-offset-4 transition-colors hover:text-olive-soft"
            >
              Create your workspace
              <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" />
            </Link>
          </motion.div>

          <div className="grid gap-4 lg:col-span-7">
            {PRINCIPLES.map((item, idx) => (
              <motion.div
                key={item.title}
                initial={{ opacity: 0, x: 18 }}
                whileInView={{ opacity: 1, x: 0 }}
                viewport={{ once: true, amount: 0.35 }}
                transition={{ duration: 0.5, ease: EASE, delay: idx * 0.08 }}
                className="flex items-start gap-4 rounded-2xl border border-olive/14 bg-cream-elevated p-5 sm:p-6"
              >
                <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-sage/30 font-mono text-xs font-bold text-olive">
                  0{idx + 1}
                </span>
                <div>
                  <h3 className="text-base font-bold text-olive">{item.title}</h3>
                  <p className="mt-1.5 text-sm leading-relaxed text-olive/72">
                    {item.description}
                  </p>
                </div>
              </motion.div>
            ))}
          </div>
        </div>
      </section>
    </>
  );
}
