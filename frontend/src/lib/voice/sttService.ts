/**
 * Provider-abstracted Speech-to-Text service.
 * Uses Web Speech API (SpeechRecognition / webkitSpeechRecognition) when available.
 * Never sends camera or screen-sharing footage anywhere for transcription.
 */

export interface STTCallbacks {
  onInterim?: (text: string) => void;
  onFinal?: (text: string) => void;
  onSpeechActivity?: () => void;
  onError?: (message: string, fatal: boolean) => void;
  onEnd?: () => void;
}

export interface ISpeechToTextProvider {
  isSupported(): boolean;
  start(callbacks: STTCallbacks): void;
  stop(): void;
}

interface SpeechRecognitionResultLike {
  isFinal: boolean;
  0: { transcript: string };
}

interface SpeechRecognitionEventLike {
  resultIndex: number;
  results: ArrayLike<SpeechRecognitionResultLike>;
}

interface SpeechRecognitionErrorEventLike {
  error: string;
}

interface SpeechRecognitionLike {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  onresult: ((ev: SpeechRecognitionEventLike) => void) | null;
  onspeechstart: (() => void) | null;
  onerror: ((ev: SpeechRecognitionErrorEventLike) => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
  abort(): void;
}

type SpeechRecognitionCtor = new () => SpeechRecognitionLike;

function getSpeechRecognitionCtor(): SpeechRecognitionCtor | null {
  if (typeof window === "undefined") return null;
  const win = window as unknown as {
    SpeechRecognition?: SpeechRecognitionCtor;
    webkitSpeechRecognition?: SpeechRecognitionCtor;
  };
  return win.SpeechRecognition || win.webkitSpeechRecognition || null;
}

export class BrowserSpeechRecognitionProvider implements ISpeechToTextProvider {
  private recognition: SpeechRecognitionLike | null = null;
  private isListening = false;
  private intentionalStop = false;

  isSupported(): boolean {
    return getSpeechRecognitionCtor() !== null;
  }

  start(callbacks: STTCallbacks): void {
    const Ctor = getSpeechRecognitionCtor();
    if (!Ctor) {
      callbacks.onError?.(
        "Live speech recognition is not supported in this browser. You can still type and submit answers manually.",
        true
      );
      return;
    }

    this.stop();
    this.intentionalStop = false;

    const rec = new Ctor();
    rec.continuous = true;
    rec.interimResults = true;
    rec.lang = "en-US";

    rec.onspeechstart = () => {
      callbacks.onSpeechActivity?.();
    };

    rec.onresult = (event) => {
      let interim = "";
      let finalChunk = "";
      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        const res = event.results[i];
        const transcript = res[0]?.transcript || "";
        if (res.isFinal) {
          finalChunk += `${transcript} `;
        } else {
          interim += transcript;
        }
      }
      if (interim.trim() || finalChunk.trim()) {
        callbacks.onSpeechActivity?.();
      }
      if (interim.trim()) {
        callbacks.onInterim?.(interim.trim());
      }
      if (finalChunk.trim()) {
        callbacks.onFinal?.(finalChunk.trim());
      }
    };

    rec.onerror = (event) => {
      if (this.intentionalStop || event.error === "aborted") return;
      if (event.error === "no-speech") {
        // Handled cleanly by our 10-second silence timer.
        return;
      }
      if (event.error === "not-allowed" || event.error === "service-not-allowed") {
        callbacks.onError?.(
          "Microphone permission was denied or revoked. Enable access or type your answer manually.",
          true
        );
        return;
      }
      if (event.error === "audio-capture") {
        callbacks.onError?.("No working microphone detected.", true);
        return;
      }
      if (event.error === "network") {
        callbacks.onError?.(
          "Speech recognition network error. You can continue speaking or type your answer manually.",
          false
        );
        return;
      }
      callbacks.onError?.(`Speech recognition error (${event.error}).`, false);
    };

    rec.onend = () => {
      this.isListening = false;
      callbacks.onEnd?.();
    };

    this.recognition = rec;
    this.isListening = true;
    try {
      rec.start();
    } catch {
      this.isListening = false;
      callbacks.onError?.("Could not start microphone transcription.", false);
    }
  }

  stop(): void {
    this.intentionalStop = true;
    this.isListening = false;
    if (this.recognition) {
      try {
        this.recognition.onresult = null;
        this.recognition.onerror = null;
        this.recognition.onend = null;
        this.recognition.onspeechstart = null;
        this.recognition.stop();
      } catch {
        // Ignore already-stopped recognition instance
      }
      this.recognition = null;
    }
  }

  get active(): boolean {
    return this.isListening;
  }
}

export function createSpeechToTextService(): BrowserSpeechRecognitionProvider {
  return new BrowserSpeechRecognitionProvider();
}
