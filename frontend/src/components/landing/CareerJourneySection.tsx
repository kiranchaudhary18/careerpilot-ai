"use client";

import * as React from "react";
import { motion, useScroll, useSpring } from "framer-motion";
import {
  Briefcase,
  Compass,
  FileSearch,
  Mic,
  Sparkles,
} from "lucide-react";

const EASE = [0.22, 1, 0.36, 1] as const;

const MILESTONES = [
  {
    number: "01",
    title: "Understand Your Resume",
    description:
      "Turn dense PDF or DOCX experience into structured clarity—surfacing formatting gaps, ATS signals, and core achievements without guesswork.",
    icon: FileSearch,
    tag: "Resume Intelligence",
  },
  {
    number: "02",
    title: "Discover Your Strengths",
    description:
      "Separate verified strengths from missing skills so you know exactly what sets you apart and where focused preparation creates momentum.",
    icon: Sparkles,
    tag: "Skill Signals",
  },
  {
    number: "03",
    title: "Find the Right Opportunities",
    description:
      "Explore live opportunities matched transparently against your actual skills, experience depth, and preferred work style.",
    icon: Briefcase,
    tag: "Job Discovery",
  },
  {
    number: "04",
    title: "Practice with AI",
    description:
      "Rehearse realistic technical, behavioral, and HR interviews with voice-led follow-ups and structured answer feedback.",
    icon: Mic,
    tag: "Mock Interview",
  },
  {
    number: "05",
    title: "Build Your Career Roadmap",
    description:
      "Map out deliberate next steps—from closing priority skill gaps to preparing for higher-scope engineering and product roles.",
    icon: Compass,
    tag: "Growth Path",
  },
];

export function CareerJourneySection() {
  const containerRef = React.useRef<HTMLDivElement>(null);
  const { scrollYProgress } = useScroll({
    target: containerRef,
    offset: ["start 0.8", "end 0.65"],
  });
  const smoothProgress = useSpring(scrollYProgress, {
    stiffness: 110,
    damping: 26,
    restDelta: 0.001,
  });

  return (
    <section
      id="journey"
      ref={containerRef}
      className="relative overflow-hidden border-y border-olive/12 bg-cream-muted/75 py-20 sm:py-28"
    >
      {/* Subtle organic shape */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -left-24 top-20 h-72 w-72 rounded-[60%_40%_50%_50%/45%_55%_45%_55%] bg-sage/18 blur-2xl"
      />

      <div className="relative mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <motion.div
          initial={{ opacity: 0, y: 18 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.35 }}
          transition={{ duration: 0.6, ease: EASE }}
          className="mx-auto max-w-2xl text-center"
        >
          <span className="inline-block font-mono text-[11px] font-bold uppercase tracking-[0.2em] text-olive/70">
            Connected Workflow
          </span>
          <h2 className="mt-3 text-3xl font-extrabold tracking-[-0.03em] text-olive sm:text-4xl lg:text-[2.75rem]">
            Your Career, Connected by{" "}
            <span className="text-sage">Intelligence.</span>
          </h2>
          <p className="mt-4 text-sm leading-relaxed text-olive/75 sm:text-base">
            Every step feeds context into the next—so your resume, job matches,
            interview prep, and growth plan move together as one system.
          </p>
        </motion.div>

        {/* Scroll-linked connected pathway */}
        <div className="relative mt-16 lg:mt-20">
          {/* Desktop center vertical line + progress fill */}
          <div
            aria-hidden="true"
            className="absolute bottom-4 left-6 top-4 w-px bg-olive/16 lg:left-1/2 lg:-translate-x-1/2"
          />
          <motion.div
            aria-hidden="true"
            style={{ scaleY: smoothProgress }}
            className="absolute bottom-4 left-6 top-4 w-[2px] origin-top bg-sage lg:left-1/2 lg:-translate-x-1/2"
          />

          <div className="space-y-10 lg:space-y-14">
            {MILESTONES.map((step, index) => {
              const Icon = step.icon;
              const isLeft = index % 2 === 0;
              return (
                <motion.div
                  key={step.number}
                  initial={{ opacity: 0, y: 24 }}
                  whileInView={{ opacity: 1, y: 0 }}
                  viewport={{ once: true, amount: 0.35 }}
                  transition={{ duration: 0.6, ease: EASE, delay: 0.05 }}
                  className="relative grid grid-cols-1 items-center gap-4 pl-16 lg:grid-cols-2 lg:gap-14 lg:pl-0"
                >
                  {/* Milestone Node positioned on the spine */}
                  <motion.div
                    initial={{ scale: 0.75, backgroundColor: "#FAF7F1" }}
                    whileInView={{ scale: 1, backgroundColor: "#A3B18A" }}
                    viewport={{ once: true, amount: 0.6 }}
                    transition={{ duration: 0.45, ease: EASE }}
                    className="absolute left-6 top-6 z-10 flex h-10 w-10 -translate-x-1/2 items-center justify-center rounded-full border-2 border-olive bg-sage text-olive shadow-[0_6px_18px_rgba(61,74,50,0.16)] lg:left-1/2 lg:top-1/2 lg:-translate-y-1/2"
                    aria-hidden="true"
                  >
                    <Icon className="h-4 w-4" />
                  </motion.div>

                  {/* Card */}
                  <div
                    className={`rounded-2xl border border-olive/16 bg-cream-elevated p-6 shadow-[0_12px_36px_rgba(61,74,50,0.06)] transition-all duration-300 hover:border-sage hover:shadow-[0_18px_46px_rgba(61,74,50,0.10)] ${
                      isLeft
                        ? "lg:col-start-1 lg:text-right"
                        : "lg:col-start-2 lg:text-left"
                    }`}
                  >
                    <div
                      className={`flex flex-wrap items-center gap-2.5 ${
                        isLeft ? "lg:justify-end" : "lg:justify-start"
                      }`}
                    >
                      <span className="font-mono text-xs font-bold tracking-wider text-sage">
                        {step.number}
                      </span>
                      <span className="rounded-full border border-olive/14 bg-sage/18 px-2.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-olive/82">
                        {step.tag}
                      </span>
                    </div>
                    <h3 className="mt-3 text-lg font-bold tracking-tight text-olive sm:text-xl">
                      {step.title}
                    </h3>
                    <p className="mt-2 text-sm leading-relaxed text-olive/74">
                      {step.description}
                    </p>
                  </div>

                  {/* Subtle number watermark on opposite desktop side */}
                  <div
                    aria-hidden="true"
                    className={`hidden select-none lg:flex ${
                      isLeft
                        ? "lg:col-start-2 lg:justify-start"
                        : "lg:col-start-1 lg:row-start-1 lg:justify-end"
                    }`}
                  >
                    <span className="font-mono text-6xl font-extrabold tracking-tighter text-olive/8">
                      {step.number}
                    </span>
                  </div>
                </motion.div>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
}
