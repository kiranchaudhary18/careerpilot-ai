"use client";

import * as React from "react";
import Link from "next/link";
import { AnimatePresence, motion } from "framer-motion";
import { ArrowRight, Mic, Sparkles, Volume2 } from "lucide-react";

const EASE = [0.22, 1, 0.36, 1] as const;

const INTERVIEWERS = {
  female: {
    id: "female" as const,
    name: "Aisha Nair",
    role: "Technical & Product Interviewer",
    image: "/avatars/aisha-interviewer.jpg",
    question:
      "Tell me about a challenging feature you shipped recently. How did you break down the architecture and trade-offs?",
    track: "Full-Stack Track · Intermediate",
  },
  male: {
    id: "male" as const,
    name: "Arjun Verma",
    role: "Engineering Systems Interviewer",
    image: "/avatars/arjun-interviewer.jpg",
    question:
      "When your backend API response slows down under load, what steps do you take first to locate the bottleneck?",
    track: "Backend Track · Intermediate",
  },
};

export function InterviewShowcaseSection() {
  const [selected, setSelected] = React.useState<"female" | "male">("female");
  const active = INTERVIEWERS[selected];

  return (
    <section
      id="ai-interview"
      className="relative overflow-hidden bg-olive py-20 text-cream sm:py-28"
    >
      {/* Subtle organic contour shapes strictly using Sage & Deep Olive */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -right-24 -top-24 h-96 w-96 rounded-[58%_42%_54%_46%/44%_62%_38%_56%] bg-sage/12 blur-3xl"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -bottom-24 -left-24 h-80 w-80 rounded-full bg-olive-deep/90 blur-2xl"
      />

      <div className="relative mx-auto grid max-w-7xl items-center gap-12 px-4 sm:px-6 lg:grid-cols-12 lg:gap-14 lg:px-8">
        {/* Left Copy Column */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.3 }}
          transition={{ duration: 0.65, ease: EASE }}
          className="lg:col-span-5"
        >
          <span className="inline-flex items-center gap-2 rounded-full border border-sage/35 bg-olive-deep/65 px-3.5 py-1 text-[11px] font-bold uppercase tracking-[0.16em] text-sage">
            <Sparkles className="h-3.5 w-3.5" />
            AI Voice Interview
          </span>

          <h2 className="mt-5 text-3xl font-extrabold leading-[1.08] tracking-[-0.03em] text-cream sm:text-4xl lg:text-[2.85rem]">
            Practice Like It&apos;s the{" "}
            <span className="text-sage">Real Thing.</span>
          </h2>

          <p className="mt-5 text-sm leading-relaxed text-cream/78 sm:text-base">
            Step into a calm, distraction-free voice interview room. Choose your
            virtual interviewer, answer naturally out loud, and get structured
            feedback tailored to your resume and target role.
          </p>

          {/* Interviewer Persona Toggle */}
          <div className="mt-8">
            <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-cream/60">
              Preview Interviewer Persona
            </p>
            <div className="mt-3 inline-flex rounded-xl border border-cream/15 bg-olive-deep/75 p-1">
              {(["female", "male"] as const).map((key) => {
                const isActive = selected === key;
                return (
                  <button
                    key={key}
                    type="button"
                    onClick={() => setSelected(key)}
                    className={`relative cursor-pointer rounded-lg px-4 py-2 text-xs font-semibold transition-colors ${
                      isActive ? "text-olive" : "text-cream/78 hover:text-cream"
                    }`}
                  >
                    {isActive && (
                      <motion.span
                        layoutId="interviewer-tab"
                        transition={{ type: "spring", stiffness: 360, damping: 30 }}
                        className="absolute inset-0 rounded-lg bg-sage"
                      />
                    )}
                    <span className="relative z-10">
                      {key === "female" ? "Aisha (Female)" : "Arjun (Male)"}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="mt-8 flex flex-wrap items-center gap-4">
            <Link
              href="/dashboard/interview"
              className="group inline-flex h-12 items-center justify-center gap-2 rounded-xl bg-sage px-6 text-sm font-bold text-olive shadow-[0_12px_30px_rgba(0,0,0,0.22)] transition-all duration-200 hover:-translate-y-0.5 hover:bg-sage-soft"
            >
              Experience AI Interviews
              <ArrowRight className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-1" />
            </Link>
            <span className="text-xs text-cream/55">
              Static interface preview · Live session starts in workspace
            </span>
          </div>
        </motion.div>

        {/* Right Interview Studio Preview */}
        <motion.div
          initial={{ opacity: 0, scale: 0.96, y: 18 }}
          whileInView={{ opacity: 1, scale: 1, y: 0 }}
          viewport={{ once: true, amount: 0.3 }}
          transition={{ duration: 0.7, ease: EASE }}
          className="lg:col-span-7"
        >
          <div className="overflow-hidden rounded-[2rem] border border-sage/30 bg-olive-deep p-4 shadow-[0_32px_80px_rgba(0,0,0,0.32)] sm:p-5">
            {/* Top Status Bar */}
            <div className="flex flex-wrap items-center justify-between gap-2 pb-4">
              <div className="inline-flex items-center gap-2 rounded-full border border-sage/30 bg-olive/80 px-3 py-1 text-[11px] font-semibold text-sage">
                <span className="relative flex h-2 w-2" aria-hidden="true">
                  <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-sage opacity-75" />
                  <span className="relative inline-flex h-2 w-2 rounded-full bg-sage" />
                </span>
                Interface Preview · Voice Ready
              </div>
              <span className="font-mono text-[11px] text-cream/62">
                {active.track}
              </span>
            </div>

            {/* Framed Interviewer Portrait */}
            <div className="relative aspect-[16/10] w-full overflow-hidden rounded-2xl border border-cream/12 bg-olive">
              <AnimatePresence mode="wait">
                <motion.img
                  key={active.id}
                  src={active.image}
                  alt={`${active.name} — ${active.role} preview`}
                  initial={{ opacity: 0, scale: 1.03 }}
                  animate={{ opacity: 1, scale: 1 }}
                  exit={{ opacity: 0, scale: 0.98 }}
                  transition={{ duration: 0.38, ease: EASE }}
                  loading="lazy"
                  className="h-full w-full object-cover object-top"
                />
              </AnimatePresence>

              {/* Soft Olive gradient vignette for legibility */}
              <div
                aria-hidden="true"
                className="pointer-events-none absolute inset-x-0 bottom-0 h-2/5 bg-gradient-to-t from-olive-deep/90 via-olive-deep/40 to-transparent"
              />

              {/* Nameplate + Waveform */}
              <div className="absolute bottom-3.5 left-3.5 right-3.5 flex flex-wrap items-end justify-between gap-3 sm:bottom-4 sm:left-4 sm:right-4">
                <div>
                  <p className="text-base font-bold text-cream sm:text-lg">
                    {active.name}
                  </p>
                  <p className="text-[11px] text-cream/75">{active.role}</p>
                </div>

                <div className="inline-flex items-center gap-2.5 rounded-xl border border-cream/15 bg-olive-deep/85 px-3 py-2 backdrop-blur-md">
                  <Volume2 className="h-3.5 w-3.5 text-sage" />
                  <div className="flex h-4 items-end gap-[3px]" aria-hidden="true">
                    {[0.4, 0.95, 0.55, 1, 0.65, 0.85, 0.45].map((h, i) => (
                      <span
                        key={i}
                        className="animate-voice-bar w-[3px] rounded-full bg-sage"
                        style={{
                          height: `${h * 100}%`,
                          animationDelay: `${i * 0.08}s`,
                        }}
                      />
                    ))}
                  </div>
                </div>
              </div>
            </div>

            {/* Question Card */}
            <div className="mt-4 flex flex-col gap-3 rounded-2xl border border-cream/12 bg-olive/70 p-4 sm:flex-row sm:items-center sm:justify-between">
              <AnimatePresence mode="wait">
                <motion.p
                  key={active.id}
                  initial={{ opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -6 }}
                  transition={{ duration: 0.28, ease: EASE }}
                  className="text-xs leading-relaxed text-cream/90 sm:text-sm"
                >
                  &ldquo;{active.question}&rdquo;
                </motion.p>
              </AnimatePresence>

              <span className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-sage/40 bg-sage/20 text-sage">
                <Mic className="h-4 w-4" />
              </span>
            </div>
          </div>
        </motion.div>
      </div>
    </section>
  );
}
