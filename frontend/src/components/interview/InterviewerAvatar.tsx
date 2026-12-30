"use client";

import * as React from "react";
import { cn } from "@/lib/utils";
import type { InterviewerGender } from "@/lib/voice/ttsService";

export type AvatarVisualState = "idle" | "speaking" | "listening" | "thinking";
export type AvatarRenderMode = "animated" | "portrait";

export interface AvatarPersona {
  id: string;
  gender: InterviewerGender;
  name: string;
  role: string;
  styleNote: string;
  portraitSrc: string;
}

export const INTERVIEWER_PERSONAS: Record<InterviewerGender, AvatarPersona> = {
  female: {
    id: "aisha-v3",
    gender: "female",
    name: "Aisha Mehta",
    role: "Senior Technical Interviewer",
    styleNote: "Structured, encouraging, and focused on engineering clarity.",
    portraitSrc: "/avatars/aisha-interviewer.jpg",
  },
  male: {
    id: "arjun-v3",
    gender: "male",
    name: "Arjun Verma",
    role: "Staff Engineering Interviewer",
    styleNote: "Calm, analytical, and focused on real-world problem solving.",
    portraitSrc: "/avatars/arjun-interviewer.jpg",
  },
};

export interface InterviewerAvatarProps {
  gender: InterviewerGender;
  state: AvatarVisualState;
  /** Monotonic counter bumped on TTS word boundaries for natural lip sync. */
  speechTick?: number;
  className?: string;
}

type Viseme = "rest" | "open" | "wide" | "round" | "mid";

const VISEME_CYCLE: readonly Viseme[] = ["open", "mid", "wide", "round", "open", "rest", "mid"];

function ArticulatedInterviewerSVG({
  gender,
  state,
  viseme,
  blinking,
  gesturePhase,
}: {
  gender: InterviewerGender;
  state: AvatarVisualState;
  viseme: Viseme;
  blinking: boolean;
  gesturePhase: number;
}) {
  const isFemale = gender === "female";
  const isSpeaking = state === "speaking";
  const isListening = state === "listening";
  const isThinking = state === "thinking";

  // Skin tones kept warm and realistic within harmonious cream/earth shades
  const skinBase = isFemale ? "#E8C7AC" : "#DFB898";
  const skinShadow = isFemale ? "#D4AD8E" : "#CA9E7C";
  const lipColor = isFemale ? "#B06D63" : "#A2685B";

  // Eyebrow lift/tilt based on real expression state
  const browOffsetY = isSpeaking ? (gesturePhase % 2 === 0 ? -2.2 : -0.8) : isListening ? -1.4 : isThinking ? 1.2 : 0;
  const mouthPath = (() => {
    if (isThinking) return "M147 137 Q160 134 173 137";
    if (!isSpeaking) {
      return isListening
        ? "M146 135 Q160 144 174 135"
        : "M148 135 Q160 142 172 135";
    }
    switch (viseme) {
      case "open":
        return "M147 134 Q160 132 173 134 Q171 148 160 148 Q149 148 147 134 Z";
      case "wide":
        return "M143 135 Q160 133 177 135 Q173 144 160 144 Q147 144 143 135 Z";
      case "round":
        return "M153 135 Q160 131 167 135 Q168 146 160 147 Q152 146 153 135 Z";
      case "mid":
        return "M146 135 Q160 134 174 135 Q170 142 160 142 Q150 142 146 135 Z";
      default:
        return "M147 135 Q160 140 173 135";
    }
  })();

  const isClosedMouth = !isSpeaking || viseme === "rest";

  // Subtle realistic hand gesture while speaking (only the arm/hand moves, NEVER the whole photo!)
  const rightHandTransform = isSpeaking
    ? gesturePhase % 3 === 0
      ? "translate(-6 -16) rotate(-14 218 205)"
      : gesturePhase % 3 === 1
      ? "translate(-2 -10) rotate(-6 218 205)"
      : "translate(-8 -20) rotate(-18 218 205)"
    : isThinking
    ? "translate(-24 -26) rotate(-28 218 205)"
    : "translate(0 0) rotate(0 218 205)";

  const leftHandTransform = isSpeaking
    ? gesturePhase % 2 === 0
      ? "translate(4 -8) rotate(8 102 205)"
      : "translate(1 -3) rotate(3 102 205)"
    : "translate(0 0) rotate(0 102 205)";

  return (
    <svg
      viewBox="0 0 320 180"
      className="h-full w-full block"
      role="img"
      aria-label={`${isFemale ? "Aisha Mehta" : "Arjun Verma"} animated AI interviewer`}
    >
      {/* Studio office backdrop (Soft Cream + Sage plant + minimalist wooden shelf) */}
      <rect width="320" height="180" fill="#F2ECE0" />
      <rect x="0" y="0" width="42" height="180" fill="#FAF7F1" opacity="0.9" />
      <line x1="42" y1="0" x2="42" y2="180" stroke="#A3B18A" strokeOpacity="0.25" strokeWidth="1" />

      {/* Bookshelf */}
      <rect x="242" y="42" width="66" height="96" rx="3" fill="#DDD2BE" />
      <rect x="248" y="48" width="54" height="24" fill="#EAE2D2" />
      <rect x="248" y="78" width="54" height="24" fill="#EAE2D2" />
      <rect x="248" y="108" width="54" height="24" fill="#EAE2D2" />
      <rect x="252" y="54" width="6" height="18" rx="1" fill="#3D4A32" opacity="0.7" />
      <rect x="260" y="57" width="5" height="15" rx="1" fill="#A3B18A" />
      <rect x="267" y="52" width="6" height="20" rx="1" fill="#5D6B51" />
      <rect x="280" y="90" width="12" height="12" rx="2" fill="#A3B18A" opacity="0.75" />

      {/* Indoor Sage Plant */}
      <rect x="52" y="108" width="18" height="22" rx="3" fill="#D2C5AE" />
      <path d="M61 108 C52 90 42 82 40 72 C52 78 60 90 61 108 Z" fill="#A3B18A" />
      <path d="M61 108 C62 84 64 70 68 62 C70 76 68 92 61 108 Z" fill="#7D8E6B" />
      <path d="M61 108 C72 90 82 82 86 76 C78 88 70 96 61 108 Z" fill="#A3B18A" />

      {/* Desk surface */}
      <rect x="0" y="156" width="320" height="24" fill="#DCD2BE" />
      <line x1="0" y1="156" x2="320" y2="156" stroke="#3D4A32" strokeOpacity="0.16" strokeWidth="1" />

      {/* Chair back hint */}
      <rect x="118" y="96" width="84" height="62" rx="16" fill="#46523C" opacity="0.22" />

      {/* Back hair for female */}
      {isFemale && (
        <path
          d="M126 98 C124 58 140 42 160 42 C180 42 196 58 194 98 C194 128 188 148 180 156 L140 156 C132 148 126 128 126 98 Z"
          fill="#2B231D"
        />
      )}

      {/* Upper body / blazer (Deep Olive #3D4A32) — grounded, NO vertical bouncing! */}
      <path
        d="M96 178 C100 144 124 134 160 134 C196 134 220 144 224 178 Z"
        fill="#3D4A32"
      />
      {/* Blazer lapels */}
      <path d="M138 138 L160 172 L150 178 L128 144 Z" fill="#323D29" />
      <path d="M182 138 L160 172 L170 178 L192 144 Z" fill="#323D29" />
      {/* Crisp Soft Cream inner shirt/blouse */}
      <path d="M144 136 L160 172 L176 136 Z" fill="#F6F1E7" />
      {!isFemale && (
        <>
          <path d="M146 136 L156 146 L160 138 L164 146 L174 136 Z" fill="#EAE2D2" />
          <circle cx="160" cy="152" r="1.4" fill="#3D4A32" opacity="0.5" />
          <circle cx="160" cy="164" r="1.4" fill="#3D4A32" opacity="0.5" />
        </>
      )}

      {/* Neck */}
      <rect x="149" y="114" width="22" height="24" rx="8" fill={skinShadow} />
      <ellipse cx="160" cy="118" rx="13" ry="6" fill={skinShadow} opacity="0.55" />

      {/* Grounded Head with subtle attentive expression only */}
      <g
        style={{
          transformOrigin: "160px 102px",
          transition: "transform 300ms ease-out",
          transform: isListening
            ? "rotate(-1.2deg)"
            : isThinking
            ? "rotate(1.6deg)"
            : "rotate(0deg)",
        }}
      >
        {/* Ears */}
        <ellipse cx="131" cy="91" rx="5" ry="8" fill={skinShadow} />
        <ellipse cx="189" cy="91" rx="5" ry="8" fill={skinShadow} />
        {isFemale && (
          <>
            <circle cx="131" cy="98" r="2.1" fill="#F6F1E7" stroke="#A3B18A" strokeWidth="0.7" />
            <circle cx="189" cy="98" r="2.1" fill="#F6F1E7" stroke="#A3B18A" strokeWidth="0.7" />
          </>
        )}

        {/* Face shape */}
        <ellipse cx="160" cy="89" rx="28" ry="33" fill={skinBase} />
        {/* Subtle cheek warmth */}
        <ellipse cx="144" cy="98" rx="6" ry="3.5" fill="#C98A7A" opacity="0.16" />
        <ellipse cx="176" cy="98" rx="6" ry="3.5" fill="#C98A7A" opacity="0.16" />

        {/* Subtle beard/stubble hint for Arjun */}
        {!isFemale && (
          <path
            d="M136 96 C137 115 147 122 160 122 C173 122 183 115 184 96 C181 107 174 113 160 113 C146 113 139 107 136 96 Z"
            fill="#2B231D"
            opacity="0.14"
          />
        )}

        {/* Hair top */}
        {isFemale ? (
          <path
            d="M130 82 C131 54 146 46 162 46 C178 46 189 56 190 82 C180 68 168 62 154 64 C142 66 134 72 130 82 Z"
            fill="#2B231D"
          />
        ) : (
          <path
            d="M131 82 C129 54 144 45 160 45 C177 45 191 55 189 82 C184 68 175 61 160 61 C145 61 136 68 131 82 Z"
            fill="#241E1A"
          />
        )}

        {/* Expressive eyebrows */}
        <g style={{ transition: "transform 220ms ease-out", transform: `translateY(${browOffsetY}px)` }}>
          <path
            d={isFemale ? "M141 79 Q147 75.5 153 79" : "M141 79 Q147 76.5 153 79.5"}
            stroke="#2B231D"
            strokeWidth={isFemale ? "2" : "2.5"}
            strokeLinecap="round"
            fill="none"
          />
          <path
            d={isFemale ? "M167 79 Q173 75.5 179 79" : "M167 79.5 Q173 76.5 179 79"}
            stroke="#2B231D"
            strokeWidth={isFemale ? "2" : "2.5"}
            strokeLinecap="round"
            fill="none"
          />
        </g>

        {/* Eyes with natural blinking */}
        {blinking ? (
          <>
            <path d="M142 89 Q147 91 152 89" stroke="#2B231D" strokeWidth="1.9" fill="none" strokeLinecap="round" />
            <path d="M168 89 Q173 91 178 89" stroke="#2B231D" strokeWidth="1.9" fill="none" strokeLinecap="round" />
          </>
        ) : (
          <>
            <ellipse cx="147" cy="88.5" rx="4.4" ry="3.2" fill="#FBF8F3" />
            <circle cx={isThinking ? 148.2 : 147} cy="88.5" r="2.2" fill="#2B231D" />
            <circle cx={isThinking ? 148.8 : 147.8} cy="87.7" r="0.7" fill="#FBF8F3" />

            <ellipse cx="173" cy="88.5" rx="4.4" ry="3.2" fill="#FBF8F3" />
            <circle cx={isThinking ? 174.2 : 173} cy="88.5" r="2.2" fill="#2B231D" />
            <circle cx={isThinking ? 174.8 : 173.8} cy="87.7" r="0.7" fill="#FBF8F3" />
          </>
        )}

        {/* Nose */}
        <path
          d="M160 91 L158.2 101 Q160 103 162.5 101"
          stroke={skinShadow}
          strokeWidth="1.6"
          fill="none"
          strokeLinecap="round"
        />

        {/* Lip-synced animated mouth / visemes (scale mapped cleanly around mouth center) */}
        <g transform="translate(0, -29)">
          {isClosedMouth ? (
            <path
              d={mouthPath}
              stroke={lipColor}
              strokeWidth="2.4"
              strokeLinecap="round"
              fill="none"
              style={{ transition: "d 120ms ease" }}
            />
          ) : (
            <>
              <path
                d={mouthPath}
                fill="#6C3D39"
                stroke={lipColor}
                strokeWidth="1.7"
                strokeLinejoin="round"
              />
              {/* Subtle upper teeth hint when speaking open/wide */}
              {(viseme === "open" || viseme === "wide") && (
                <path
                  d="M150 135 Q160 134 170 135 L169 138 Q160 138.5 151 138 Z"
                  fill="#F6F1E7"
                />
              )}
            </>
          )}
        </g>
      </g>

      {/* Articulated Left Arm & Hand (subtle conversational gesture when speaking) */}
      <g
        style={{
          transition: "transform 360ms cubic-bezier(0.22, 1, 0.36, 1)",
          transform: leftHandTransform,
        }}
      >
        <path d="M98 178 C100 162 108 158 118 164 L126 178 Z" fill="#3D4A32" />
        <ellipse cx="123" cy="166" rx="9" ry="6" fill={skinBase} stroke={skinShadow} strokeWidth="0.9" />
      </g>

      {/* Articulated Right Arm & Hand (natural expressive hand gesture while asking questions!) */}
      <g
        style={{
          transition: "transform 360ms cubic-bezier(0.22, 1, 0.36, 1)",
          transform: rightHandTransform,
        }}
      >
        <path d="M222 178 C220 160 212 154 202 158 L196 178 Z" fill="#3D4A32" />
        {/* Open conversational palm & fingers */}
        <path
          d="M196 164 C193 156 196 150 201 151 C204 148 209 150 209 155 C212 153 215 156 213 161 L208 168 C203 170 198 169 196 164 Z"
          fill={skinBase}
          stroke={skinShadow}
          strokeWidth="0.9"
        />
      </g>
    </svg>
  );
}

/**
 * 16:9 Studio AI Interviewer stage with zero whole-image bouncing:
 * - Default "animated" mode: articulated lips/visemes, eye blinks, eyebrows,
 *   and expressive hand gestures driven by real TTS speech state & word events.
 * - Optional "portrait" mode: rock-steady photorealistic portrait + equalizer.
 */
export function InterviewerAvatar({
  gender,
  state,
  speechTick = 0,
  className,
}: InterviewerAvatarProps) {
  const persona = INTERVIEWER_PERSONAS[gender];
  const isSpeaking = state === "speaking";
  const isListening = state === "listening";
  const isThinking = state === "thinking";

  const [mode, setMode] = React.useState<AvatarRenderMode>("animated");
  const [blinking, setBlinking] = React.useState(false);
  const [autoTick, setAutoTick] = React.useState(0);

  // Natural involuntary blinking every ~3.8 seconds
  React.useEffect(() => {
    const id = window.setInterval(() => {
      setBlinking(true);
      window.setTimeout(() => setBlinking(false), 150);
    }, 3800);
    return () => window.clearInterval(id);
  }, []);

  // Steady lip/gesture cadence fallback during speech (works even when voices omit onBoundary)
  React.useEffect(() => {
    if (!isSpeaking) return;
    const id = window.setInterval(() => {
      setAutoTick((t) => t + 1);
    }, 220);
    return () => window.clearInterval(id);
  }, [isSpeaking]);

  const combinedTick = speechTick + autoTick;
  const viseme: Viseme = isSpeaking
    ? VISEME_CYCLE[combinedTick % VISEME_CYCLE.length]
    : "rest";
  const gesturePhase = Math.floor(combinedTick / 4);

  const statusLabel = isSpeaking
    ? "Speaking"
    : isListening
    ? "Listening"
    : isThinking
    ? "Thinking"
    : "Ready";

  return (
    <div className={cn("w-full", className)}>
      <div
        className={cn(
          "relative aspect-video w-full overflow-hidden rounded-2xl border-2 bg-cream-muted transition-colors duration-300 shadow-[0_18px_45px_rgba(61,74,50,0.16)]",
          isSpeaking && "border-sage ring-4 ring-sage/30",
          isListening && "border-olive ring-4 ring-sage/20",
          isThinking && "border-sage/70",
          state === "idle" && "border-olive/22"
        )}
      >
        {mode === "animated" ? (
          <ArticulatedInterviewerSVG
            gender={gender}
            state={state}
            viseme={viseme}
            blinking={blinking}
            gesturePhase={gesturePhase}
          />
        ) : (
          /* eslint-disable-next-line @next/next/no-img-element */
          <img
            src={persona.portraitSrc}
            alt={`${persona.name}, ${persona.role}`}
            className="h-full w-full object-cover object-top"
          />
        )}

        {/* Bottom Deep Olive nameplate scrim */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-x-0 bottom-0 h-24 bg-gradient-to-t from-olive/82 via-olive/30 to-transparent"
        />

        {/* Top-left live status indicator */}
        <div className="absolute left-3.5 top-3.5 inline-flex items-center gap-2 rounded-full border border-cream/25 bg-olive/85 px-3 py-1.5 text-xs font-semibold text-cream backdrop-blur-sm">
          <span
            className={cn(
              "h-2 w-2 rounded-full",
              isSpeaking && "bg-sage animate-pulse",
              isListening && "bg-sage animate-ping",
              isThinking && "bg-cream animate-pulse",
              state === "idle" && "bg-cream/60"
            )}
          />
          <span>{statusLabel}</span>
          {isSpeaking && (
            <span className="ml-0.5 inline-flex items-end gap-0.5 h-3" aria-hidden="true">
              <span className="w-0.5 h-3 bg-sage rounded-full animate-voice-bar" />
              <span
                className="w-0.5 h-3 bg-cream rounded-full animate-voice-bar"
                style={{ animationDelay: "0.16s" }}
              />
              <span
                className="w-0.5 h-3 bg-sage rounded-full animate-voice-bar"
                style={{ animationDelay: "0.32s" }}
              />
            </span>
          )}
        </div>

        {/* Top-right subtle mode switcher (Animated Character vs Steady Portrait) */}
        <div className="absolute right-3.5 top-3.5 inline-flex items-center rounded-lg border border-cream/25 bg-olive/80 p-0.5 text-[11px] font-semibold text-cream backdrop-blur-sm">
          <button
            type="button"
            onClick={() => setMode("animated")}
            className={cn(
              "rounded-md px-2.5 py-1 transition-colors cursor-pointer",
              mode === "animated" ? "bg-sage text-olive" : "text-cream/80 hover:text-cream"
            )}
          >
            Animated
          </button>
          <button
            type="button"
            onClick={() => setMode("portrait")}
            className={cn(
              "rounded-md px-2.5 py-1 transition-colors cursor-pointer",
              mode === "portrait" ? "bg-sage text-olive" : "text-cream/80 hover:text-cream"
            )}
          >
            Portrait
          </button>
        </div>

        {/* Bottom nameplate */}
        <div className="absolute bottom-3.5 left-4 right-4 flex items-end justify-between gap-3">
          <div>
            <h2 className="text-lg sm:text-xl font-bold tracking-tight text-cream">
              {persona.name}
            </h2>
            <p className="text-xs font-medium text-cream/85">{persona.role}</p>
          </div>
          {isListening && (
            <span className="hidden sm:inline-flex items-center gap-1.5 rounded-full bg-cream/92 px-3 py-1 text-[11px] font-semibold text-olive">
              Your turn to speak
            </span>
          )}
        </div>
      </div>
    </div>
  );
}
