"use client";

import * as React from "react";
import { AnimatePresence, motion } from "framer-motion";
import { ArrowRight, CheckCircle2, Layers, Sparkles } from "lucide-react";

const EASE = [0.22, 1, 0.36, 1] as const;

const PATH_NODES = [
  {
    id: "frontend",
    step: "01",
    role: "Frontend Developer",
    scope: "Interface craft & user experience",
    summary:
      "Focus on semantic UI architecture, accessibility, responsive layout systems, and clean API integration.",
    competencies: ["TypeScript", "React / Next.js", "Accessibility", "State Design"],
    milestone: "Build polished, testable user flows end-to-end.",
  },
  {
    id: "fullstack",
    step: "02",
    role: "Full Stack Developer",
    scope: "End-to-end product delivery",
    summary:
      "Expand from browser interfaces into REST APIs, relational data modeling, authentication, and deployment reliability.",
    competencies: ["FastAPI / Node", "PostgreSQL", "Auth Flows", "API Contracts"],
    milestone: "Ship complete features across database, backend, and UI.",
  },
  {
    id: "senior",
    step: "03",
    role: "Senior Developer",
    scope: "Architecture & technical leverage",
    summary:
      "Reason deeply about performance trade-offs, system observability, maintainability, and mentoring peers through code reviews.",
    competencies: ["System Design", "Observability", "Testing Strategy", "Performance"],
    milestone: "Own complex initiatives with clear technical judgment.",
  },
  {
    id: "lead",
    step: "04",
    role: "Engineering Lead",
    scope: "Cross-team direction & quality bar",
    summary:
      "Bridge product goals and engineering execution—aligning architecture decisions, roadmap clarity, and team growth.",
    competencies: ["Technical Strategy", "Mentorship", "Cross-Team Alignment", "Quality Standards"],
    milestone: "Guide teams toward calm, sustainable product velocity.",
  },
];

export function InteractiveRoadmapSection() {
  const [activeId, setActiveId] = React.useState(PATH_NODES[0].id);
  const activeIndex = PATH_NODES.findIndex((n) => n.id === activeId);
  const active = PATH_NODES[activeIndex];

  return (
    <section
      id="career-roadmap"
      className="relative overflow-hidden bg-cream py-20 sm:py-28"
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <motion.div
          initial={{ opacity: 0, y: 18 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.35 }}
          transition={{ duration: 0.6, ease: EASE }}
          className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between"
        >
          <div className="max-w-2xl">
            <span className="inline-block font-mono text-[11px] font-bold uppercase tracking-[0.2em] text-olive/70">
              Illustrative Path Explorer
            </span>
            <h2 className="mt-3 text-3xl font-extrabold tracking-[-0.03em] text-olive sm:text-4xl lg:text-[2.75rem]">
              See Where Your Potential Can{" "}
              <span className="text-sage">Take You.</span>
            </h2>
          </div>
          <p className="max-w-sm text-xs leading-relaxed text-olive/64 sm:text-sm">
            Select any milestone below to inspect an illustrative example career
            progression—not a guaranteed path or timeline.
          </p>
        </motion.div>

        {/* Interactive Node Chain */}
        <div className="relative mt-14">
          {/* Desktop Animated Path Line */}
          <div
            aria-hidden="true"
            className="absolute left-8 right-8 top-9 hidden h-[2px] bg-olive/14 lg:block"
          />
          <motion.div
            aria-hidden="true"
            className="absolute left-8 top-9 hidden h-[2px] origin-left bg-sage lg:block"
            initial={false}
            animate={{
              width: `${(activeIndex / (PATH_NODES.length - 1)) * 88}%`,
            }}
            transition={{ duration: 0.5, ease: EASE }}
          />

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {PATH_NODES.map((node, idx) => {
              const isSelected = node.id === activeId;
              const isReached = idx <= activeIndex;
              return (
                <button
                  key={node.id}
                  type="button"
                  onClick={() => setActiveId(node.id)}
                  onMouseEnter={() => setActiveId(node.id)}
                  aria-pressed={isSelected}
                  className={`group relative cursor-pointer rounded-2xl border p-5 text-left transition-all duration-300 ${
                    isSelected
                      ? "border-olive bg-olive text-cream shadow-[0_18px_44px_rgba(61,74,50,0.20)]"
                      : "border-olive/16 bg-cream-elevated text-olive hover:border-sage hover:bg-cream-muted/60"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span
                      className={`inline-flex h-8 w-8 items-center justify-center rounded-full font-mono text-[11px] font-bold transition-colors ${
                        isSelected
                          ? "bg-sage text-olive"
                          : isReached
                          ? "bg-sage/45 text-olive"
                          : "bg-olive/10 text-olive/70"
                      }`}
                    >
                      {node.step}
                    </span>
                    {idx < PATH_NODES.length - 1 && (
                      <ArrowRight
                        aria-hidden="true"
                        className={`hidden h-4 w-4 lg:block ${
                          isSelected ? "text-sage" : "text-olive/35"
                        }`}
                      />
                    )}
                  </div>

                  <p className="mt-4 text-base font-bold tracking-tight">
                    {node.role}
                  </p>
                  <p
                    className={`mt-1 text-xs ${
                      isSelected ? "text-cream/76" : "text-olive/66"
                    }`}
                  >
                    {node.scope}
                  </p>
                </button>
              );
            })}
          </div>
        </div>

        {/* Active Node Detail Panel */}
        <div className="mt-6 overflow-hidden rounded-3xl border border-olive/16 bg-cream-elevated p-6 shadow-[0_12px_36px_rgba(61,74,50,0.06)] sm:p-8">
          <AnimatePresence mode="wait">
            <motion.div
              key={active.id}
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              transition={{ duration: 0.28, ease: EASE }}
              className="grid gap-8 lg:grid-cols-12 lg:items-center"
            >
              <div className="lg:col-span-7">
                <div className="inline-flex items-center gap-2 rounded-full bg-sage/25 px-3 py-1 text-[11px] font-bold uppercase tracking-wider text-olive">
                  <Layers className="h-3.5 w-3.5" />
                  Stage {active.step} · Example Scope
                </div>
                <h3 className="mt-4 text-2xl font-extrabold tracking-tight text-olive">
                  {active.role}
                </h3>
                <p className="mt-2.5 text-sm leading-relaxed text-olive/76 sm:text-[15px]">
                  {active.summary}
                </p>
                <div className="mt-5 flex items-center gap-2 text-xs font-semibold text-olive">
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-sage" />
                  <span>{active.milestone}</span>
                </div>
              </div>

              <div className="rounded-2xl border border-olive/12 bg-cream p-5 lg:col-span-5">
                <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-olive/72">
                  <Sparkles className="h-3.5 w-3.5 text-sage" />
                  Focus Competencies
                </div>
                <div className="mt-4 flex flex-wrap gap-2">
                  {active.competencies.map((item) => (
                    <span
                      key={item}
                      className="rounded-xl border border-olive/16 bg-cream-elevated px-3 py-1.5 text-xs font-semibold text-olive"
                    >
                      {item}
                    </span>
                  ))}
                </div>
                <div className="mt-5 h-1.5 w-full overflow-hidden rounded-full bg-olive/10">
                  <motion.div
                    className="h-full rounded-full bg-sage"
                    initial={false}
                    animate={{ width: `${((activeIndex + 1) / PATH_NODES.length) * 100}%` }}
                    transition={{ duration: 0.45, ease: EASE }}
                  />
                </div>
                <p className="mt-2 text-[10px] text-olive/58">
                  Illustrative stage {activeIndex + 1} of {PATH_NODES.length}
                </p>
              </div>
            </motion.div>
          </AnimatePresence>
        </div>
      </div>
    </section>
  );
}
