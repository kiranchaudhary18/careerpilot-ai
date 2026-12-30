/**
 * Provider-abstracted Text-to-Speech service.
 * Default implementation uses browser SpeechSynthesis (zero API cost / zero key).
 * Replace ITextToSpeechProvider later to plug in a realistic neural voice service.
 */

export type InterviewerGender = "female" | "male";

export interface TTSVoiceOptions {
  gender: InterviewerGender;
  rate?: number;
  pitch?: number;
  volume?: number;
  utteranceKey?: string;
}

export interface TTSCallbacks {
  onStart?: () => void;
  onEnd?: () => void;
  onError?: (reason: string) => void;
  onBoundary?: () => void;
}

export interface ITextToSpeechProvider {
  isSupported(): boolean;
  speak(text: string, options: TTSVoiceOptions, callbacks?: TTSCallbacks): void;
  stop(): void;
  pause(): void;
  resume(): void;
}

const FEMALE_HINTS = [
  "aria",
  "jenny",
  "samantha",
  "victoria",
  "karen",
  "moira",
  "tessa",
  "neerja",
  "heera",
  "zira",
  "susan",
  "female",
  "google uk english female",
  "google us english",
];

const MALE_HINTS = [
  "david",
  "mark",
  "daniel",
  "alex",
  "rishi",
  "prabhat",
  "oliver",
  "arthur",
  "male",
  "google uk english male",
  "guy",
  "christopher",
];

function selectBestVoice(
  voices: SpeechSynthesisVoice[],
  gender: InterviewerGender
): SpeechSynthesisVoice | null {
  if (voices.length === 0) return null;
  const english = voices.filter((v) => v.lang.toLowerCase().startsWith("en"));
  const pool = english.length > 0 ? english : voices;
  const hints = gender === "female" ? FEMALE_HINTS : MALE_HINTS;

  for (const hint of hints) {
    const match = pool.find((v) => v.name.toLowerCase().includes(hint));
    if (match) return match;
  }
  return pool[0] ?? null;
}

export class BrowserSpeechSynthesisProvider implements ITextToSpeechProvider {
  private lastSpokenKey: string | null = null;
  private active = false;

  isSupported(): boolean {
    return typeof window !== "undefined" && "speechSynthesis" in window;
  }

  private getSynth(): SpeechSynthesis | null {
    return this.isSupported() ? window.speechSynthesis : null;
  }

  resetDuplicateGuard(): void {
    this.lastSpokenKey = null;
  }

  speak(text: string, options: TTSVoiceOptions, callbacks?: TTSCallbacks): void {
    const cleanText = text.trim();
    if (!cleanText) {
      callbacks?.onEnd?.();
      return;
    }

    if (options.utteranceKey && options.utteranceKey === this.lastSpokenKey && this.active) {
      return;
    }

    const synth = this.getSynth();
    if (!synth) {
      callbacks?.onError?.("Voice playback is not supported in this browser.");
      callbacks?.onEnd?.();
      return;
    }

    this.stop();
    this.lastSpokenKey = options.utteranceKey ?? null;

    const utterance = new SpeechSynthesisUtterance(cleanText);
    const chosenVoice = selectBestVoice(synth.getVoices(), options.gender);
    if (chosenVoice) {
      utterance.voice = chosenVoice;
      utterance.lang = chosenVoice.lang;
    } else {
      utterance.lang = "en-US";
    }
    utterance.rate = options.rate ?? 1.0;
    utterance.pitch = options.pitch ?? (options.gender === "female" ? 1.05 : 0.94);
    utterance.volume = options.volume ?? 1.0;

    let finished = false;
    const finishOnce = (cb?: () => void) => {
      if (finished) return;
      finished = true;
      this.active = false;
      cb?.();
    };

    utterance.onstart = () => {
      this.active = true;
      callbacks?.onStart?.();
    };
    utterance.onboundary = () => {
      callbacks?.onBoundary?.();
    };
    utterance.onend = () => finishOnce(callbacks?.onEnd);
    utterance.onerror = (event) => {
      if (event.error === "canceled" || event.error === "interrupted") {
        finishOnce();
        return;
      }
      finishOnce(() => {
        callbacks?.onError?.(`Speech synthesis error: ${event.error || "unavailable"}`);
        callbacks?.onEnd?.();
      });
    };

    this.active = true;
    try {
      synth.speak(utterance);
    } catch {
      finishOnce(() => {
        callbacks?.onError?.("Unable to start voice playback.");
        callbacks?.onEnd?.();
      });
    }
  }

  stop(): void {
    const synth = this.getSynth();
    this.active = false;
    if (synth) {
      try {
        synth.cancel();
      } catch {
        // Ignore browser cancel quirk
      }
    }
  }

  pause(): void {
    const synth = this.getSynth();
    if (synth && synth.speaking && !synth.paused) {
      try {
        synth.pause();
      } catch {
        // Ignore unsupported pause
      }
    }
  }

  resume(): void {
    const synth = this.getSynth();
    if (synth && synth.paused) {
      try {
        synth.resume();
      } catch {
        // Ignore unsupported resume
      }
    }
  }
}

export function createTextToSpeechService(): BrowserSpeechSynthesisProvider {
  return new BrowserSpeechSynthesisProvider();
}
