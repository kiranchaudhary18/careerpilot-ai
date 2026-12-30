"use client";

import * as React from "react";
import Link from "next/link";
import { motion } from "framer-motion";
import { ArrowRight, Sparkles } from "lucide-react";

const EASE = [0.22, 1, 0.36, 1] as const;

export function FinalCtaSection() {
  return (
    <section className="relative bg-cream pb-20 sm:pb-28">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <motion.div
          initial={{ opacity: 0, y: 24 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.3 }}
          transition={{ duration: 0.65, ease: EASE }}
          className="relative overflow-hidden rounded-[2.5rem] border border-olive-deep bg-olive px-6 py-16 text-center text-cream shadow-[0_30px_80px_rgba(61,74,50,0.22)] sm:px-12 sm:py-24"
        >
          {/* Animated subtle organic backdrop shapes strictly in Sage & Olive */}
          <motion.div
            aria-hidden="true"
            animate={{ scale: [1, 1.08, 1], rotate: [0, 8, 0] }}
            transition={{ duration: 14, repeat: Infinity, ease: "easeInOut" }}
            className="pointer-events-none absolute -left-24 -top-24 h-80 w-80 rounded-[55%_45%_60%_40%/45%_60%_40%_55%] bg-sage/18 blur-2xl"
          />
          <motion.div
            aria-hidden="true"
            animate={{ scale: [1, 1.06, 1], rotate: [0, -10, 0] }}
            transition={{ duration: 16, repeat: Infinity, ease: "easeInOut" }}
            className="pointer-events-none absolute -bottom-24 -right-24 h-96 w-96 rounded-[45%_55%_42%_58%/58%_42%_55%_45%] bg-sage/16 blur-3xl"
          />

          {/* Subtle curved orbital SVG */}
          <svg
            viewBox="0 0 900 320"
            className="pointer-events-none absolute inset-0 h-full w-full opacity-25"
            fill="none"
            aria-hidden="true"
          >
            <path
              d="M-40 270 Q 220 60 460 180 T 940 70"
              stroke="#A3B18A"
              strokeWidth="1.5"
              strokeDasharray="6 8"
            />
            <path
              d="M-20 110 Q 280 280 560 120 T 940 230"
              stroke="#F6F1E7"
              strokeOpacity="0.35"
              strokeWidth="1"
            />
          </svg>

          <div className="relative mx-auto max-w-2xl">
            <span className="inline-flex items-center gap-2 rounded-full border border-sage/40 bg-olive-deep/70 px-4 py-1.5 text-[11px] font-bold uppercase tracking-[0.16em] text-sage">
              <Sparkles className="h-3.5 w-3.5" />
              Begin With Clarity
            </span>

            <h2 className="mt-6 text-3xl font-extrabold leading-[1.06] tracking-[-0.03em] text-cream sm:text-5xl">
              Your Next Chapter Starts with{" "}
              <span className="text-sage">One Step.</span>
            </h2>

            <p className="mx-auto mt-5 max-w-xl text-sm leading-relaxed text-cream/78 sm:text-base">
              Understand your strengths, explore opportunities and move towards
              your career goals with CareerPilot AI.
            </p>

            <div className="mt-9 flex flex-wrap items-center justify-center gap-3.5">
              <Link
                href="/register"
                className="group inline-flex h-12 items-center justify-center gap-2 rounded-xl bg-sage px-7 text-sm font-bold text-olive shadow-[0_14px_34px_rgba(0,0,0,0.22)] transition-all duration-200 hover:-translate-y-0.5 hover:bg-sage-soft"
              >
                Start Your Career Journey
                <ArrowRight className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-1" />
              </Link>
              <Link
                href="/login"
                className="inline-flex h-12 items-center justify-center rounded-xl border border-cream/25 bg-olive-deep/45 px-6 text-sm font-semibold text-cream transition-colors hover:bg-olive-deep/80"
              >
                Sign In to Workspace
              </Link>
            </div>
          </div>
        </motion.div>
      </div>
    </section>
  );
}
