"use client";

import * as React from "react";
import {
  AlertCircle,
  Camera,
  CameraOff,
  CheckCircle2,
  Clock,
  ExternalLink,
  Loader2,
  Mic,
  MicOff,
  Monitor,
  MonitorOff,
  Play,
  RotateCcw,
  Send,
  ShieldAlert,
  ShieldCheck,
  SkipForward,
  Square,
  Trophy,
  Volume2,
} from "lucide-react";
import {
  INTERVIEWER_PERSONAS,
  InterviewerAvatar,
  type AvatarVisualState,
} from "@/components/interview/InterviewerAvatar";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { Textarea } from "@/components/ui/Textarea";
import { apiRequest } from "@/lib/api-client";
import {
  transitionInterviewState,
  type InterviewRoomState,
} from "@/lib/voice/interviewStateMachine";
import {
  requestCameraAndMic,
  requestScreenShare,
  stopMediaStream,
  type PermissionStateLabel,
} from "@/lib/voice/mediaService";
import { createSpeechToTextService } from "@/lib/voice/sttService";
import {
  createTextToSpeechService,
  type InterviewerGender,
} from "@/lib/voice/ttsService";
import type {
  FinalInterviewReport,
  InterviewQuestionPublic,
  InterviewSessionDetail,
  ResumeRecord,
} from "@/types/api";

const INTERVIEW_TYPE_OPTIONS = [
  { id: "technical", label: "Technical Interview", defaultRole: "Software Engineer" },
  { id: "hr", label: "HR Interview", defaultRole: "Software Engineer" },
  { id: "fullstack", label: "Full Stack Developer", defaultRole: "Full Stack Developer" },
  { id: "frontend", label: "Frontend Developer", defaultRole: "Frontend Developer" },
  { id: "backend", label: "Backend Developer", defaultRole: "Backend Developer" },
  { id: "ai_ml", label: "AI Engineer", defaultRole: "AI Engineer" },
  { id: "custom", label: "Custom Interview", defaultRole: "" },
] as const;

const DURATION_OPTIONS = [
  { minutes: 10, maxQuestions: 5, label: "10 minutes (5 questions)" },
  { minutes: 20, maxQuestions: 8, label: "20 minutes (8 questions)" },
  { minutes: 30, maxQuestions: 12, label: "30 minutes (12 questions)" },
] as const;

const SILENCE_TIMEOUT_SECONDS = 10;

export interface JobApplyContext {
  title: string;
  company?: string;
  provider?: string;
  applyUrl: string;
}

export interface VoiceInterviewRoomProps {
  resumes: ResumeRecord[];
  defaultResumeId?: string;
  jobContext?: JobApplyContext | null;
  onExit: () => void;
  onSessionCompleted?: () => void;
}

function isSafeExternalUrl(url: string | undefined | null): boolean {
  if (!url) return false;
  return /^https?:\/\//i.test(url.trim());
}

const PASS_SCORE_THRESHOLD = 5.0;
const REQUIRED_PASSED_QUESTIONS = 3;

function formatTimer(totalSec: number): string {
  const safe = Math.max(0, totalSec);
  const mins = Math.floor(safe / 60);
  const secs = safe % 60;
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export function VoiceInterviewRoom({
  resumes,
  defaultResumeId = "",
  jobContext = null,
  onExit,
  onSessionCompleted,
}: VoiceInterviewRoomProps) {
  // Setup state
  const [selectedType, setSelectedType] = React.useState<string>(jobContext ? "custom" : "technical");
  const [customRole, setCustomRole] = React.useState(jobContext?.title || "Full Stack Developer");
  const [difficulty, setDifficulty] = React.useState<"beginner" | "intermediate" | "advanced">("intermediate");
  const [durationMinutes, setDurationMinutes] = React.useState<number>(10);
  const [gender, setGender] = React.useState<InterviewerGender>("female");
  const [enableScreenShare, setEnableScreenShare] = React.useState(false);
  const [resumeId, setResumeId] = React.useState(defaultResumeId || resumes[0]?.id || "");
  const [questionScores, setQuestionScores] = React.useState<Record<string, number>>({});
  const [redirectCountdown, setRedirectCountdown] = React.useState<number | null>(null);
  const hasAutoRedirectedRef = React.useRef(false);

  // State machine — jump straight to camera/mic permissions when coming from a job Apply click
  const [roomState, setRoomState] = React.useState<InterviewRoomState>(
    jobContext ? "requesting_permissions" : "setup"
  );
  const [tabSwitchWarnings, setTabSwitchWarnings] = React.useState(0);
  const [tabWarningOpen, setTabWarningOpen] = React.useState(false);
  const screenPromptOpenRef = React.useRef(false);

  // Media & permissions
  const [cameraStatus, setCameraStatus] = React.useState<PermissionStateLabel>("idle");
  const [micStatus, setMicStatus] = React.useState<PermissionStateLabel>("idle");
  const [cameraMuted, setCameraMuted] = React.useState(false);
  const [micMuted, setMicMuted] = React.useState(false);
  const [screenActive, setScreenActive] = React.useState(false);
  const [permError, setPermError] = React.useState<string | null>(null);
  const [requestingPerms, setRequestingPerms] = React.useState(false);

  const cameraStreamRef = React.useRef<MediaStream | null>(null);
  const micStreamRef = React.useRef<MediaStream | null>(null);
  const screenStreamRef = React.useRef<MediaStream | null>(null);
  const videoElRef = React.useRef<HTMLVideoElement | null>(null);

  // Voice services
  const ttsRef = React.useRef(createTextToSpeechService());
  const sttRef = React.useRef(createSpeechToTextService());
  const [voiceWarning, setVoiceWarning] = React.useState<string | null>(null);
  const [speechTick, setSpeechTick] = React.useState(0);

  // Session & Q/A
  const [session, setSession] = React.useState<InterviewSessionDetail | null>(null);
  const [currentQuestion, setCurrentQuestion] = React.useState<InterviewQuestionPublic | null>(null);
  const [finalTranscript, setFinalTranscript] = React.useState("");
  const [interimTranscript, setInterimTranscript] = React.useState("");
  const [lastFeedback, setLastFeedback] = React.useState<string | null>(null);
  const [report, setReport] = React.useState<FinalInterviewReport | null>(null);
  const [errorMsg, setErrorMsg] = React.useState<string | null>(null);

  // Timers & guards
  const [silenceLeft, setSilenceLeft] = React.useState<number>(SILENCE_TIMEOUT_SECONDS);
  const [remainingSeconds, setRemainingSeconds] = React.useState<number>(durationMinutes * 60);
  const userSpokeRef = React.useRef(false);
  const submittingRef = React.useRef(false);
  const skippingRef = React.useRef(false);
  const mountedRef = React.useRef(true);
  const roomStateRef = React.useRef<InterviewRoomState>("setup");

  React.useEffect(() => {
    roomStateRef.current = roomState;
  }, [roomState]);

  const setSafeState = React.useCallback((next: InterviewRoomState) => {
    setRoomState((prev) => {
      const target = transitionInterviewState(prev, next);
      roomStateRef.current = target;
      return target;
    });
  }, []);

  const isInterviewActive =
    roomState === "preparing" ||
    roomState === "interviewer_speaking" ||
    roomState === "listening" ||
    roomState === "processing_answer" ||
    roomState === "generating_next_question" ||
    roomState === "question_skipped";

  const exitFullscreenSafe = React.useCallback(() => {
    if (typeof document !== "undefined" && document.fullscreenElement) {
      void document.exitFullscreen?.().catch(() => {});
    }
  }, []);

  const cleanupAllMedia = React.useCallback(() => {
    ttsRef.current.stop();
    sttRef.current.stop();
    stopMediaStream(cameraStreamRef.current);
    stopMediaStream(micStreamRef.current);
    stopMediaStream(screenStreamRef.current);
    cameraStreamRef.current = null;
    micStreamRef.current = null;
    screenStreamRef.current = null;
    setScreenActive(false);
    exitFullscreenSafe();
  }, [exitFullscreenSafe]);

  // Proctoring / focus lock while interview is active:
  // warns on tab close/reload and detects tab switches cleanly.
  React.useEffect(() => {
    if (!isInterviewActive) return;

    const handleBeforeUnload = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = "Your live interview is still in progress. Are you sure you want to leave?";
      return event.returnValue;
    };

    const handleVisibilityChange = () => {
      if (document.hidden && !screenPromptOpenRef.current) {
        setTabSwitchWarnings((prev) => prev + 1);
        setTabWarningOpen(true);
      }
    };

    const handleWindowBlur = () => {
      if (!screenPromptOpenRef.current && document.hidden) {
        setTabWarningOpen(true);
      }
    };

    window.addEventListener("beforeunload", handleBeforeUnload);
    document.addEventListener("visibilitychange", handleVisibilityChange);
    window.addEventListener("blur", handleWindowBlur);
    return () => {
      window.removeEventListener("beforeunload", handleBeforeUnload);
      document.removeEventListener("visibilitychange", handleVisibilityChange);
      window.removeEventListener("blur", handleWindowBlur);
    };
  }, [isInterviewActive]);

  React.useEffect(() => {
    mountedRef.current = true;
    const tts = ttsRef.current;
    const stt = sttRef.current;
    return () => {
      mountedRef.current = false;
      tts.stop();
      stt.stop();
      stopMediaStream(cameraStreamRef.current);
      stopMediaStream(micStreamRef.current);
      stopMediaStream(screenStreamRef.current);
    };
  }, []);

  // Attach webcam stream to video element whenever available
  React.useEffect(() => {
    const el = videoElRef.current;
    if (!el) return;
    if (cameraStreamRef.current && !cameraMuted) {
      el.srcObject = cameraStreamRef.current;
    } else {
      el.srcObject = null;
    }
  }, [cameraStatus, cameraMuted, roomState]);

  // Overall interview countdown timer
  React.useEffect(() => {
    if (
      roomState !== "interviewer_speaking" &&
      roomState !== "listening" &&
      roomState !== "processing_answer" &&
      roomState !== "generating_next_question"
    ) {
      return;
    }
    const id = window.setInterval(() => {
      setRemainingSeconds((prev) => Math.max(0, prev - 1));
    }, 1000);
    return () => window.clearInterval(id);
  }, [roomState]);

  const stopListening = React.useCallback(() => {
    sttRef.current.stop();
  }, []);

  const startListening = React.useCallback(() => {
    if (!mountedRef.current) return;
    if (roomStateRef.current === "paused" || roomStateRef.current === "completed") return;
    userSpokeRef.current = false;
    setSilenceLeft(SILENCE_TIMEOUT_SECONDS);
    setSafeState("listening");

    if (micMuted) return;
    if (!sttRef.current.isSupported()) {
      setVoiceWarning(
        "Live speech-to-text is not supported in this browser. Type your answer below and click Submit."
      );
      return;
    }

    sttRef.current.start({
      onSpeechActivity: () => {
        userSpokeRef.current = true;
        setSilenceLeft(SILENCE_TIMEOUT_SECONDS);
      },
      onInterim: (text) => {
        userSpokeRef.current = true;
        setSilenceLeft(SILENCE_TIMEOUT_SECONDS);
        setInterimTranscript(text);
      },
      onFinal: (text) => {
        userSpokeRef.current = true;
        setSilenceLeft(SILENCE_TIMEOUT_SECONDS);
        setInterimTranscript("");
        setFinalTranscript((prev) => (prev ? `${prev} ${text}` : text));
      },
      onError: (msg) => {
        if (mountedRef.current) setVoiceWarning(msg);
      },
    });
  }, [micMuted, setSafeState]);

  const speakQuestion = React.useCallback(
    (text: string, utteranceKey: string) => {
      stopListening();
      setInterimTranscript("");
      setSafeState("interviewer_speaking");
      ttsRef.current.speak(
        text,
        { gender, utteranceKey },
        {
          onBoundary: () => {
            if (mountedRef.current) setSpeechTick((n) => n + 1);
          },
          onError: (reason) => {
            if (mountedRef.current) setVoiceWarning(reason);
          },
          onEnd: () => {
            if (!mountedRef.current) return;
            if (roomStateRef.current === "interviewer_speaking") {
              startListening();
            }
          },
        }
      );
    },
    [gender, setSafeState, startListening, stopListening]
  );

  const completeSession = React.useCallback(
    async (sessId: string) => {
      stopListening();
      ttsRef.current.stop();
      setSafeState("processing_answer");
      try {
        const rep = await apiRequest<FinalInterviewReport>(
          `/api/v1/interviews/sessions/${encodeURIComponent(sessId)}/complete`,
          { method: "POST" }
        );
        if (!mountedRef.current) return;
        setReport(rep);
        setSafeState("completed");
        cleanupAllMedia();
        onSessionCompleted?.();
      } catch (err) {
        if (!mountedRef.current) return;
        setErrorMsg(err instanceof Error ? err.message : "Could not generate final report.");
        setSafeState("completed");
        cleanupAllMedia();
      }
    },
    [cleanupAllMedia, onSessionCompleted, setSafeState, stopListening]
  );

  const fetchNextOrComplete = React.useCallback(
    async (sess: InterviewSessionDetail, askedCount: number) => {
      if (askedCount >= sess.max_questions) {
        await completeSession(sess.id);
        return;
      }
      setSafeState("generating_next_question");
      try {
        const nextQ = await apiRequest<InterviewQuestionPublic>(
          `/api/v1/interviews/sessions/${encodeURIComponent(sess.id)}/next-question`,
          { method: "POST" }
        );
        if (!mountedRef.current) return;
        setSession((prev) =>
          prev ? { ...prev, questions: [...prev.questions, nextQ] } : prev
        );
        setCurrentQuestion(nextQ);
        setFinalTranscript("");
        setInterimTranscript("");
        setSilenceLeft(SILENCE_TIMEOUT_SECONDS);
        skippingRef.current = false;
        submittingRef.current = false;
        speakQuestion(nextQ.question_text, `q-${nextQ.id}`);
      } catch (err) {
        if (!mountedRef.current) return;
        setErrorMsg(err instanceof Error ? err.message : "Unable to generate next question.");
        setSafeState("error");
      }
    },
    [completeSession, setSafeState, speakQuestion]
  );

  const handleSkipQuestion = React.useCallback(
    async (reason: "silence_timeout" | "user_skipped") => {
      if (!session || !currentQuestion || skippingRef.current || submittingRef.current) return;
      skippingRef.current = true;
      stopListening();
      ttsRef.current.stop();
      setSafeState("question_skipped");
      try {
        await apiRequest<InterviewQuestionPublic>(
          `/api/v1/interviews/sessions/${encodeURIComponent(session.id)}/skip`,
          {
            method: "POST",
            body: { question_id: currentQuestion.id, reason },
          }
        );
        if (!mountedRef.current) return;
        setLastFeedback(
          reason === "silence_timeout"
            ? "No response detected for 10 seconds — moved to the next question."
            : "Question skipped — moving to the next question."
        );
        await fetchNextOrComplete(session, session.questions.length);
      } catch (err) {
        skippingRef.current = false;
        if (!mountedRef.current) return;
        setErrorMsg(err instanceof Error ? err.message : "Could not skip question.");
        setSafeState("listening");
      }
    },
    [currentQuestion, fetchNextOrComplete, session, setSafeState, stopListening]
  );

  // 10-second silence countdown — ONLY runs while actively listening and no text/speech present
  React.useEffect(() => {
    if (roomState !== "listening" || !currentQuestion || micMuted) return;
    if (interimTranscript.trim() || finalTranscript.trim()) return;

    const timer = window.setInterval(() => {
      if (userSpokeRef.current) {
        userSpokeRef.current = false;
        setSilenceLeft(SILENCE_TIMEOUT_SECONDS);
        return;
      }
      setSilenceLeft((prev) => {
        if (prev <= 1) {
          window.clearInterval(timer);
          void handleSkipQuestion("silence_timeout");
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => window.clearInterval(timer);
  }, [
    currentQuestion,
    finalTranscript,
    handleSkipQuestion,
    interimTranscript,
    micMuted,
    roomState,
  ]);

  const handleSubmitAnswer = React.useCallback(async () => {
    if (!session || !currentQuestion || submittingRef.current || skippingRef.current) return;
    if (roomStateRef.current === "interviewer_speaking") return;
    const text = (finalTranscript || interimTranscript).trim();
    if (!text) {
      setErrorMsg("Please speak or type your answer before submitting.");
      return;
    }

    submittingRef.current = true;
    stopListening();
    ttsRef.current.stop();
    setErrorMsg(null);
    setSafeState("processing_answer");

    try {
      const resp = await apiRequest<{
        score: number;
        current_difficulty: string;
        evaluation: { beginner_friendly_feedback?: string };
      }>(
        `/api/v1/interviews/sessions/${encodeURIComponent(session.id)}/answer`,
        {
          method: "POST",
          body: {
            question_id: currentQuestion.id,
            answer_text: text,
          },
        }
      );
      if (!mountedRef.current) return;
      setQuestionScores((prev) => ({
        ...prev,
        [currentQuestion.id]: resp.score,
      }));
      setSession((prev) =>
        prev ? { ...prev, current_difficulty: resp.current_difficulty } : prev
      );
      setLastFeedback(
        resp.evaluation?.beginner_friendly_feedback || `Answer evaluated (${resp.score}/10).`
      );
      await fetchNextOrComplete(session, session.questions.length);
    } catch (err) {
      submittingRef.current = false;
      if (!mountedRef.current) return;
      setErrorMsg(err instanceof Error ? err.message : "Failed to evaluate answer.");
      setSafeState("listening");
    }
  }, [currentQuestion, fetchNextOrComplete, finalTranscript, interimTranscript, session, setSafeState, stopListening]);

  const beginLiveSession = React.useCallback(async (streamsAlreadyVerified = false) => {
    // Hard gate: interview CANNOT start unless BOTH camera and microphone are granted.
    const hasBoth =
      (streamsAlreadyVerified ||
        (cameraStatus === "granted" && micStatus === "granted")) &&
      Boolean(cameraStreamRef.current) &&
      Boolean(micStreamRef.current);
    if (!hasBoth) {
      setPermError(
        "Both Camera and Microphone permissions are required to start the voice interview. Please click Enable Camera & Mic and allow both."
      );
      setSafeState("requesting_permissions");
      return;
    }

    const typeOpt = INTERVIEW_TYPE_OPTIONS.find((t) => t.id === selectedType);
    const targetRole =
      selectedType === "custom"
        ? customRole.trim() || "Software Engineer"
        : typeOpt?.defaultRole || "Software Engineer";
    const durOpt =
      DURATION_OPTIONS.find((d) => d.minutes === durationMinutes) || DURATION_OPTIONS[0];

    setErrorMsg(null);
    setTabSwitchWarnings(0);
    setTabWarningOpen(false);
    setQuestionScores({});
    setRedirectCountdown(null);
    hasAutoRedirectedRef.current = false;
    setRemainingSeconds((jobContext ? 10 : durOpt.minutes) * 60);
    setSafeState("preparing");

    // Request fullscreen so the user stays in a distraction-free locked interview screen.
    if (typeof document !== "undefined" && !document.fullscreenElement) {
      void document.documentElement.requestFullscreen?.().catch(() => {});
    }

    try {
      const created = await apiRequest<InterviewSessionDetail>("/api/v1/interviews/sessions", {
        method: "POST",
        body: {
          resume_id: resumeId || null,
          target_role: jobContext?.title || targetRole,
          company_name: jobContext?.company || null,
          interview_type: selectedType === "custom" ? "mixed" : selectedType,
          difficulty,
          max_questions: jobContext ? 5 : durOpt.maxQuestions,
          max_follow_up_depth: 2,
        },
      });
      if (!mountedRef.current) return;
      const firstQ = created.questions[0] ?? null;
      setSession(created);
      setCurrentQuestion(firstQ);
      setFinalTranscript("");
      setInterimTranscript("");
      setLastFeedback(null);
      if (firstQ) {
        const persona = INTERVIEWER_PERSONAS[gender];
        const intro = `Hello, I am ${persona.name}. Welcome to your ${targetRole} interview. Here is your first question. ${firstQ.question_text}`;
        speakQuestion(intro, `intro-${firstQ.id}`);
      } else {
        setErrorMsg("No opening question was returned.");
        setSafeState("error");
      }
    } catch (err) {
      if (!mountedRef.current) return;
      setErrorMsg(err instanceof Error ? err.message : "Could not start interview session.");
      setSafeState("error");
    }
  }, [cameraStatus, customRole, difficulty, durationMinutes, gender, jobContext, micStatus, resumeId, selectedType, setSafeState, speakQuestion]);

  const passedCount = React.useMemo(
    () =>
      Object.values(questionScores).filter((score) => score >= PASS_SCORE_THRESHOLD).length,
    [questionScores]
  );
  const qualifiedForApply = Boolean(
    jobContext &&
      isSafeExternalUrl(jobContext.applyUrl) &&
      passedCount >= REQUIRED_PASSED_QUESTIONS
  );

  // Automatically redirect to the official job application page when qualified (>= 3/5 passed).
  React.useEffect(() => {
    if (roomState !== "completed" || !qualifiedForApply || !jobContext?.applyUrl) return;
    if (hasAutoRedirectedRef.current) return;

    const targetUrl = jobContext.applyUrl.trim();
    const timer = window.setInterval(() => {
      setRedirectCountdown((prev) => {
        const current = prev === null ? 3 : prev;
        if (current <= 1) {
          window.clearInterval(timer);
          hasAutoRedirectedRef.current = true;
          window.open(targetUrl, "_blank", "noopener,noreferrer");
          return 0;
        }
        return current - 1;
      });
    }, 1000);
    return () => window.clearInterval(timer);
  }, [jobContext, qualifiedForApply, roomState]);

  const handleRequestPermissions = async () => {
    if (requestingPerms) return;
    setRequestingPerms(true);
    setPermError(null);
    try {
      const res = await requestCameraAndMic({ camera: true, microphone: true });
      cameraStreamRef.current = res.cameraStream;
      micStreamRef.current = res.micStream;
      setCameraStatus(res.cameraStatus);
      setMicStatus(res.micStatus);

      if (enableScreenShare && (selectedType === "technical" || selectedType === "fullstack" || selectedType === "frontend" || selectedType === "backend" || selectedType === "ai_ml")) {
        const screenRes = await requestScreenShare();
        if (screenRes.stream) {
          screenStreamRef.current = screenRes.stream;
          setScreenActive(true);
          const track = screenRes.stream.getVideoTracks()[0];
          if (track) {
            track.onended = () => {
              screenStreamRef.current = null;
              setScreenActive(false);
            };
          }
        } else if (screenRes.errorMessage) {
          setPermError([res.errorMessage, screenRes.errorMessage].filter(Boolean).join(" "));
        }
      } else if (res.errorMessage) {
        setPermError(res.errorMessage);
      }

      if (res.micStatus === "denied") {
        setMicMuted(true);
      }
      if (res.cameraStatus === "denied") {
        setCameraMuted(true);
      }

      // Automatically start the interview as soon as BOTH camera and microphone are granted.
      if (res.cameraStatus === "granted" && res.micStatus === "granted" && res.cameraStream && res.micStream) {
        setCameraMuted(false);
        setMicMuted(false);
        await beginLiveSession(true);
      }
    } finally {
      if (mountedRef.current) setRequestingPerms(false);
    }
  };

  const handleToggleScreenShare = async () => {
    if (screenActive && screenStreamRef.current) {
      stopMediaStream(screenStreamRef.current);
      screenStreamRef.current = null;
      setScreenActive(false);
      return;
    }
    screenPromptOpenRef.current = true;
    const res = await requestScreenShare();
    window.setTimeout(() => {
      screenPromptOpenRef.current = false;
    }, 500);
    if (res.stream) {
      screenStreamRef.current = res.stream;
      setScreenActive(true);
      const track = res.stream.getVideoTracks()[0];
      if (track) {
        track.onended = () => {
          screenStreamRef.current = null;
          setScreenActive(false);
        };
      }
    } else if (res.errorMessage) {
      setVoiceWarning(res.errorMessage);
    }
  };

  const handleRepeatQuestion = () => {
    if (!currentQuestion) return;
    ttsRef.current.resetDuplicateGuard();
    speakQuestion(currentQuestion.question_text, `repeat-${currentQuestion.id}-${Math.random()}`);
  };

  const handleToggleMic = () => {
    const nextMuted = !micMuted;
    setMicMuted(nextMuted);
    if (micStreamRef.current) {
      for (const t of micStreamRef.current.getAudioTracks()) {
        t.enabled = !nextMuted;
      }
    }
    if (nextMuted) {
      stopListening();
    } else if (roomState === "listening") {
      startListening();
    }
  };

  const handleToggleCamera = () => {
    const nextOff = !cameraMuted;
    setCameraMuted(nextOff);
    if (cameraStreamRef.current) {
      for (const t of cameraStreamRef.current.getVideoTracks()) {
        t.enabled = !nextOff;
      }
    }
  };

  const handleEndInterview = async () => {
    stopListening();
    ttsRef.current.stop();
    if (session && session.questions.some((q) => q.answered)) {
      await completeSession(session.id);
    } else {
      cleanupAllMedia();
      onExit();
    }
  };

  const avatarState: AvatarVisualState =
    roomState === "interviewer_speaking"
      ? "speaking"
      : roomState === "listening"
      ? "listening"
      : roomState === "preparing" ||
        roomState === "processing_answer" ||
        roomState === "generating_next_question"
      ? "thinking"
      : "idle";

  const persona = INTERVIEWER_PERSONAS[gender];

  // ---------------- SETUP SCREEN ----------------
  if (roomState === "setup") {
    return (
      <div className="space-y-6">
        <Card padding="lg" className="space-y-6">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <Badge variant="lime">Real-Time Voice Interview</Badge>
              <h2 className="mt-2 text-2xl font-bold tracking-tight text-olive">
                Configure Your Mock Interview
              </h2>
              <p className="mt-1 text-sm text-olive/70">
                Choose your role, level, duration, and AI interviewer. Questions adapt automatically to your spoken answers.
              </p>
            </div>
            <Button variant="secondary" size="sm" onClick={onExit}>
              Back to History
            </Button>
          </div>

          {jobContext && (
            <div className="rounded-xl border border-sage/60 bg-sage/20 px-4 py-3 text-sm text-olive">
              <p className="font-semibold">
                Application Qualification Interview: {jobContext.title}
                {jobContext.company ? ` — ${jobContext.company}` : ""}
              </p>
              <p className="mt-0.5 text-xs text-olive/80">
                Complete this 10-minute, 5-question interview. Score at least{" "}
                <strong>{REQUIRED_PASSED_QUESTIONS} out of 5</strong> questions (≥ {PASS_SCORE_THRESHOLD}/10 each)
                to automatically unlock and redirect to the official {jobContext.provider || "job"} application link.
              </p>
            </div>
          )}

          <div className="grid gap-5 md:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-xs font-semibold text-olive">
                Interview Type
              </label>
              <select
                value={selectedType}
                onChange={(e) => setSelectedType(e.target.value)}
                className="h-10 w-full rounded-lg border border-olive/20 bg-cream-muted/55 px-3 text-sm text-olive"
              >
                {INTERVIEW_TYPE_OPTIONS.map((opt) => (
                  <option key={opt.id} value={opt.id}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            {selectedType === "custom" ? (
              <Input
                label="Custom Role Title"
                value={customRole}
                onChange={(e) => setCustomRole(e.target.value)}
                placeholder="e.g., DevOps Engineer"
              />
            ) : (
              <div>
                <label className="mb-1.5 block text-xs font-semibold text-olive">
                  Experience Level
                </label>
                <select
                  value={difficulty}
                  onChange={(e) =>
                    setDifficulty(e.target.value as "beginner" | "intermediate" | "advanced")
                  }
                  className="h-10 w-full rounded-lg border border-olive/20 bg-cream-muted/55 px-3 text-sm text-olive"
                >
                  <option value="beginner">Beginner</option>
                  <option value="intermediate">Intermediate</option>
                  <option value="advanced">Advanced</option>
                </select>
              </div>
            )}

            <div>
              <label className="mb-1.5 block text-xs font-semibold text-olive">
                Interview Duration
              </label>
              <select
                value={durationMinutes}
                onChange={(e) => setDurationMinutes(Number(e.target.value))}
                className="h-10 w-full rounded-lg border border-olive/20 bg-cream-muted/55 px-3 text-sm text-olive"
              >
                {DURATION_OPTIONS.map((d) => (
                  <option key={d.minutes} value={d.minutes}>
                    {d.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-semibold text-olive">
                Personalize with Resume (Optional)
              </label>
              <select
                value={resumeId}
                onChange={(e) => setResumeId(e.target.value)}
                className="h-10 w-full rounded-lg border border-olive/20 bg-cream-muted/55 px-3 text-sm text-olive"
              >
                <option value="">General questions</option>
                {resumes.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.original_filename}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Interviewer Selection */}
          <div>
            <p className="mb-2.5 text-xs font-semibold text-olive">Select AI Interviewer</p>
            <div className="grid gap-4 sm:grid-cols-2">
              {(["female", "male"] as InterviewerGender[]).map((g) => {
                const p = INTERVIEWER_PERSONAS[g];
                const selected = gender === g;
                return (
                  <button
                    key={g}
                    type="button"
                    onClick={() => setGender(g)}
                    className={`flex items-center gap-4 rounded-xl border p-3.5 text-left transition-all cursor-pointer ${
                      selected
                        ? "border-olive bg-sage/24 shadow-[0_4px_14px_rgba(61,74,50,0.1)]"
                        : "border-olive/16 bg-cream hover:border-olive/35"
                    }`}
                  >
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={p.portraitSrc}
                      alt={p.name}
                      className="h-16 w-24 shrink-0 rounded-lg object-cover object-top border border-olive/20"
                    />
                    <div className="min-w-0">
                      <p className="font-semibold text-olive">{p.name}</p>
                      <p className="text-xs text-olive/70">{p.role}</p>
                      <p className="mt-1 text-[11px] text-olive/60">{p.styleNote}</p>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Screen sharing toggle */}
          {selectedType !== "hr" && (
            <label className="flex items-start gap-3 rounded-xl border border-olive/14 bg-cream p-4 cursor-pointer">
              <input
                type="checkbox"
                checked={enableScreenShare}
                onChange={(e) => setEnableScreenShare(e.target.checked)}
                className="mt-0.5 h-4 w-4 accent-[#3D4A32]"
              />
              <div>
                <p className="text-sm font-semibold text-olive">
                  Technical interview with optional screen sharing
                </p>
                <p className="text-xs text-olive/68">
                  Your browser will ask before sharing a screen or window. Screen footage stays local and is never uploaded or recorded.
                </p>
              </div>
            </label>
          )}

          <div className="flex justify-end gap-3 border-t border-olive/12 pt-4">
            <Button variant="secondary" onClick={onExit}>
              Cancel
            </Button>
            <Button variant="primary" size="lg" onClick={() => setSafeState("requesting_permissions")}>
              <Play className="h-4 w-4" />
              Continue to Permissions
            </Button>
          </div>
        </Card>
      </div>
    );
  }

  // ---------------- PERMISSIONS SCREEN ----------------
  if (roomState === "requesting_permissions") {
    return (
      <Card padding="lg" className="mx-auto max-w-2xl space-y-6">
        <div className="flex items-center gap-3">
          <span className="inline-flex h-11 w-11 items-center justify-center rounded-xl bg-sage/30 text-olive">
            <ShieldCheck className="h-6 w-6" />
          </span>
          <div>
            <h2 className="text-xl font-bold text-olive">Camera & Microphone Permissions</h2>
            <p className="text-xs text-olive/70">
              {jobContext
                ? `Applying for ${jobContext.title}${jobContext.company ? ` at ${jobContext.company}` : ""} · Interview starts automatically once granted`
                : "Privacy-first local browser access · Interview starts automatically once granted"}
            </p>
          </div>
        </div>

        <p className="text-sm leading-relaxed text-olive/80">
          CareerPilot AI uses your camera for a realistic self-preview and your microphone for live
          speech-to-text answers. <strong>No audio, video, or screen-share footage is secretly recorded, stored, or uploaded.</strong>
        </p>

        <div className="grid gap-3 sm:grid-cols-3 text-xs">
          <div className="rounded-lg border border-olive/15 bg-cream p-3">
            <p className="font-semibold text-olive">Camera (Required)</p>
            <p className="mt-1 capitalize font-medium text-olive/80">
              {cameraStatus === "granted" ? "✓ Granted" : cameraStatus === "denied" ? "✗ Denied" : "Required"}
            </p>
          </div>
          <div className="rounded-lg border border-olive/15 bg-cream p-3">
            <p className="font-semibold text-olive">Microphone (Required)</p>
            <p className="mt-1 capitalize font-medium text-olive/80">
              {micStatus === "granted" ? "✓ Granted" : micStatus === "denied" ? "✗ Denied" : "Required"}
            </p>
          </div>
          <div className="rounded-lg border border-olive/15 bg-cream p-3">
            <p className="font-semibold text-olive">Screen Share</p>
            <p className="mt-1 text-olive/70">
              {enableScreenShare ? (screenActive ? "✓ Active" : "Optional") : "Off"}
            </p>
          </div>
        </div>

        {permError && (
          <div role="alert" className="flex items-start gap-2 rounded-xl border border-dashed border-olive/40 bg-cream-muted px-4 py-3 text-xs text-olive">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{permError}</span>
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-olive/12 pt-4">
          <Button
            variant="secondary"
            disabled={requestingPerms}
            onClick={() => (jobContext ? onExit() : setSafeState("setup"))}
          >
            Back
          </Button>
          <Button
            variant="primary"
            size="lg"
            disabled={requestingPerms}
            onClick={() => void handleRequestPermissions()}
          >
            {requestingPerms ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Starting Interview...
              </>
            ) : cameraStatus === "denied" || micStatus === "denied" ? (
              <>
                <Play className="h-4 w-4" />
                Retry Camera &amp; Mic &amp; Start
              </>
            ) : (
              <>
                <Play className="h-4 w-4" />
                Allow Camera &amp; Mic &amp; Start Interview
              </>
            )}
          </Button>
        </div>
      </Card>
    );
  }

  // ---------------- COMPLETED REPORT ----------------
  if (roomState === "completed") {
    return (
      <Card padding="lg" className="space-y-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h2 className="flex items-center gap-2 text-2xl font-bold text-olive">
              <Trophy className="h-6 w-6 text-olive" />
              Interview Completed
            </h2>
            <p className="mt-1 text-sm text-olive/70">
              {report?.scoring_explanation || "Your session has ended."}
            </p>
          </div>
          {report && (
            <Badge variant="lime" className="text-base px-4 py-1.5">
              {Math.round(report.overall_score)}/100
            </Badge>
          )}
        </div>

        {errorMsg && (
          <div className="rounded-xl border border-dashed border-olive/40 bg-cream-muted px-4 py-3 text-xs text-olive">
            {errorMsg}
          </div>
        )}

        {jobContext && (
          <div
            className={`rounded-xl border p-4 text-sm ${
              qualifiedForApply
                ? "border-sage bg-sage/24 text-olive"
                : "border-dashed border-olive/40 bg-cream-muted text-olive"
            }`}
          >
            {qualifiedForApply ? (
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="font-bold">
                    ✓ Qualified! {passedCount}/5 questions passed — Application Unlocked
                  </p>
                  <p className="mt-0.5 text-xs text-olive/80">
                    {redirectCountdown && redirectCountdown > 0
                      ? `Opening the official ${jobContext.provider || "job"} application page in ${redirectCountdown}s...`
                      : `Official ${jobContext.provider || "job"} application page opened in a new tab (or click the button if popups were blocked).`}
                  </p>
                </div>
                <a
                  href={jobContext.applyUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex h-10 items-center gap-2 rounded-lg bg-olive px-4 text-xs font-semibold text-cream hover:bg-olive-soft"
                >
                  Apply on {jobContext.provider || "Official Site"}
                  <ExternalLink className="h-3.5 w-3.5" />
                </a>
              </div>
            ) : (
              <div>
                <p className="font-bold">
                  Not Qualified Yet — {passedCount}/5 questions passed (minimum {REQUIRED_PASSED_QUESTIONS}/5 required)
                </p>
                <p className="mt-0.5 text-xs text-olive/78">
                  Review the suggested topics below and retry the interview to unlock the official{" "}
                  {jobContext.provider || "job"} application link.
                </p>
              </div>
            )}
          </div>
        )}

        {report && (
          <>
            <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-6 text-xs">
              <div className="rounded-lg border border-olive/14 bg-cream p-3">
                <p className="text-olive/65">Technical</p>
                <p className="mt-1 text-lg font-bold text-olive">{Math.round(report.technical_knowledge_score)}</p>
              </div>
              <div className="rounded-lg border border-olive/14 bg-cream p-3">
                <p className="text-olive/65">Problem Solving</p>
                <p className="mt-1 text-lg font-bold text-olive">{Math.round(report.problem_solving_score)}</p>
              </div>
              <div className="rounded-lg border border-olive/14 bg-cream p-3">
                <p className="text-olive/65">Communication</p>
                <p className="mt-1 text-lg font-bold text-olive">{Math.round(report.communication_score)}</p>
              </div>
              <div className="rounded-lg border border-olive/14 bg-cream p-3">
                <p className="text-olive/65">Projects</p>
                <p className="mt-1 text-lg font-bold text-olive">{Math.round(report.project_explanation_score)}</p>
              </div>
              <div className="rounded-lg border border-olive/14 bg-cream p-3">
                <p className="text-olive/65">Answered</p>
                <p className="mt-1 text-lg font-bold text-olive">{report.questions_answered ?? "-"}</p>
              </div>
              <div className="rounded-lg border border-olive/14 bg-cream p-3">
                <p className="text-olive/65">Skipped</p>
                <p className="mt-1 text-lg font-bold text-olive">{report.questions_skipped ?? 0}</p>
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2 text-xs">
              <div>
                <p className="font-semibold text-olive mb-1.5">Strong Areas</p>
                <ul className="space-y-1 text-olive/85">
                  {report.strong_areas.map((a, i) => (
                    <li key={i} className="flex items-start gap-1.5">
                      <CheckCircle2 className="h-3.5 w-3.5 mt-0.5 text-olive shrink-0" />
                      {a}
                    </li>
                  ))}
                </ul>
              </div>
              <div>
                <p className="font-semibold text-olive mb-1.5">Suggested Topics to Study</p>
                <ul className="space-y-1 text-olive/85 list-disc pl-4">
                  {report.personalized_preparation_plan.map((p, i) => (
                    <li key={i}>{p}</li>
                  ))}
                </ul>
              </div>
            </div>
          </>
        )}

        <div className="flex justify-end gap-3 border-t border-olive/12 pt-4">
          <Button variant="secondary" onClick={onExit}>
            Back to Interview History
          </Button>
          <Button
            variant="primary"
            onClick={() => {
              setSession(null);
              setCurrentQuestion(null);
              setReport(null);
              setFinalTranscript("");
              setInterimTranscript("");
              setLastFeedback(null);
              setErrorMsg(null);
              setSafeState("setup");
            }}
          >
            Start Another Interview
          </Button>
        </div>
      </Card>
    );
  }

  // ---------------- FULL-SCREEN LIVE INTERVIEW ROOM ----------------
  const qIndex = session?.questions.length ?? 0;
  const qMax = session?.max_questions ?? 5;
  const progressPct = qMax > 0 ? Math.min(100, Math.round((qIndex / qMax) * 100)) : 0;
  const showSilenceBanner =
    roomState === "listening" &&
    !micMuted &&
    !interimTranscript.trim() &&
    !finalTranscript.trim();

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto bg-cream p-4 sm:p-6">
      <div className="mx-auto max-w-7xl space-y-5">
      {/* Blocking tab-switch warning overlay */}
      {tabWarningOpen && (
        <div
          role="alertdialog"
          aria-modal="true"
          className="fixed inset-0 z-[60] flex items-center justify-center bg-olive-deep/85 p-4 backdrop-blur-sm"
        >
          <div className="w-full max-w-md rounded-2xl border border-sage/50 bg-cream-elevated p-6 text-center shadow-[0_24px_60px_rgba(0,0,0,0.35)] space-y-4">
            <span className="mx-auto inline-flex h-12 w-12 items-center justify-center rounded-full bg-olive text-cream">
              <ShieldAlert className="h-6 w-6 text-sage" />
            </span>
            <h3 className="text-xl font-bold text-olive">Stay on the Interview Tab</h3>
            <p className="text-sm text-olive/78">
              Tab switching was detected while your live interview is in progress.
              Please stay on this screen until you complete or end the interview.
            </p>
            <p className="inline-flex items-center rounded-md bg-sage/28 px-3 py-1 text-xs font-semibold text-olive">
              Tab-switch warnings: {tabSwitchWarnings}
            </p>
            <div>
              <Button
                variant="primary"
                fullWidth
                onClick={() => {
                  setTabWarningOpen(false);
                  if (!document.fullscreenElement) {
                    void document.documentElement.requestFullscreen?.().catch(() => {});
                  }
                }}
              >
                Return to Interview
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* Top status bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-olive/12 pb-3">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="dark">{session?.target_role || persona.name}</Badge>
          <Badge variant="default">
            Q{qIndex} / {qMax}
          </Badge>
          <Badge variant="outline" className="capitalize">
            Difficulty: {session?.current_difficulty || difficulty}
          </Badge>
          <Badge variant="lime">
            <ShieldCheck className="mr-1 h-3 w-3" /> Focus Locked
          </Badge>
          {tabSwitchWarnings > 0 && (
            <Badge variant="warning">
              <ShieldAlert className="mr-1 h-3 w-3" /> {tabSwitchWarnings} Tab Warning{tabSwitchWarnings === 1 ? "" : "s"}
            </Badge>
          )}
          {screenActive && <Badge variant="lime">Screen Sharing Active</Badge>}
        </div>
        <div className="flex items-center gap-3 text-xs font-semibold text-olive">
          <span className="inline-flex items-center gap-1.5 rounded-lg border border-olive/18 bg-cream-elevated px-3 py-1.5">
            <Clock className="h-3.5 w-3.5" />
            {formatTimer(remainingSeconds)}
          </span>
        </div>
      </div>

      {/* Progress bar */}
      <div className="h-1.5 w-full overflow-hidden rounded-full bg-sage/25">
        <div
          className="h-full rounded-full bg-olive transition-all duration-300"
          style={{ width: `${progressPct}%` }}
        />
      </div>

      {(errorMsg || voiceWarning) && (
        <div role="alert" className="flex items-start gap-2 rounded-xl border border-dashed border-olive/40 bg-cream-muted px-4 py-2.5 text-xs text-olive">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{errorMsg || voiceWarning}</span>
        </div>
      )}

      {/* Main split room */}
      <div className="grid gap-6 lg:grid-cols-12 items-start">
        {/* LEFT/CENTER — AI Interviewer Avatar + Question */}
        <div className="lg:col-span-7 space-y-5">
          <Card padding="lg" className="flex flex-col items-center justify-center bg-cream-elevated">
            <InterviewerAvatar gender={gender} state={avatarState} speechTick={speechTick} />

            {/* 10-second silence countdown */}
            {showSilenceBanner && (
              <div
                className={`mt-5 flex flex-wrap items-center justify-center gap-3 rounded-xl border px-4 py-2.5 text-xs font-semibold ${
                  silenceLeft <= 4
                    ? "border-olive bg-olive text-cream"
                    : "border-sage bg-sage/22 text-olive"
                }`}
              >
                <span>
                  {silenceLeft <= 4
                    ? `Skipping in ${silenceLeft}s — speak now to answer`
                    : `Waiting for your answer (${silenceLeft}s)`}
                </span>
                <button
                  type="button"
                  onClick={() => setSilenceLeft(SILENCE_TIMEOUT_SECONDS)}
                  className={`rounded-md px-2.5 py-1 text-[11px] font-bold cursor-pointer ${
                    silenceLeft <= 4
                      ? "bg-cream text-olive"
                      : "bg-olive text-cream"
                  }`}
                >
                  Need more time
                </button>
              </div>
            )}

            {/* Current question box */}
            <div className="mt-6 w-full rounded-xl border border-olive/14 bg-cream p-5">
              <div className="flex items-center justify-between gap-2 mb-2">
                <span className="text-[11px] font-semibold uppercase tracking-wider text-olive/60">
                  {roomState === "preparing"
                    ? "Preparing Interview"
                    : roomState === "generating_next_question"
                    ? "Preparing Next Question"
                    : currentQuestion?.is_follow_up
                    ? "Adaptive Follow-Up Question"
                    : "Current Question"}
                </span>
                {currentQuestion && (
                  <button
                    type="button"
                    onClick={handleRepeatQuestion}
                    className="inline-flex items-center gap-1 text-xs font-semibold text-olive hover:underline cursor-pointer"
                  >
                    <Volume2 className="h-3.5 w-3.5" />
                    Repeat
                  </button>
                )}
              </div>

              {roomState === "preparing" || roomState === "generating_next_question" ? (
                <div className="flex items-center gap-2 py-4 text-sm text-olive/70">
                  <Loader2 className="h-4 w-4 animate-spin text-olive" />
                  <span>
                    {roomState === "preparing"
                      ? "Setting up your personalized opening question..."
                      : "Adapting the next question based on your answer..."}
                  </span>
                </div>
              ) : (
                <p className="text-base font-semibold leading-relaxed text-olive">
                  {currentQuestion?.question_text || "Loading question..."}
                </p>
              )}
            </div>

            {lastFeedback && (
              <p className="mt-3 w-full rounded-lg border border-sage/45 bg-sage/18 px-3.5 py-2 text-xs text-olive">
                <strong>Previous feedback:</strong> {lastFeedback}
              </p>
            )}
          </Card>
        </div>

        {/* RIGHT — Webcam Preview & Live Transcription */}
        <div className="lg:col-span-5 space-y-4">
          <Card padding="sm" className="overflow-hidden">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-semibold text-olive">Your Camera</span>
              <span className="text-[11px] text-olive/65">
                {cameraStatus === "granted" && !cameraMuted ? "Local preview" : "Camera off"}
              </span>
            </div>
            <div className="relative aspect-video w-full overflow-hidden rounded-lg bg-olive flex items-center justify-center">
              {cameraStatus === "granted" && !cameraMuted ? (
                <video
                  ref={videoElRef}
                  autoPlay
                  muted
                  playsInline
                  className="h-full w-full object-cover scale-x-[-1]"
                />
              ) : (
                <div className="text-center text-xs text-cream/75">
                  <CameraOff className="mx-auto mb-1.5 h-6 w-6 text-cream/60" />
                  Camera preview disabled
                </div>
              )}
            </div>
          </Card>

          <Card padding="sm" className="space-y-3">
            <CardHeader className="mb-0">
              <div>
                <CardTitle className="text-sm">Live Answer Transcript</CardTitle>
                <CardDescription className="text-xs">
                  {roomState === "listening"
                    ? "Speak naturally — you can also edit before submitting."
                    : "Paused while interviewer speaks."}
                </CardDescription>
              </div>
              {roomState === "listening" && !micMuted && (
                <span className="inline-flex h-2.5 w-2.5 rounded-full bg-sage animate-pulse" />
              )}
            </CardHeader>

            <Textarea
              value={finalTranscript}
              onChange={(e) => setFinalTranscript(e.target.value)}
              placeholder="Your spoken answer will appear here, or type your response manually..."
              className="min-h-[120px]"
              disabled={
                roomState === "processing_answer" ||
                roomState === "generating_next_question" ||
                roomState === "preparing"
              }
            />

            {interimTranscript && (
              <p className="rounded-lg bg-sage/18 px-3 py-1.5 text-xs italic text-olive/80">
                Hearing: {interimTranscript}
              </p>
            )}

            <div className="flex flex-wrap gap-2">
              <Button
                variant="primary"
                size="sm"
                className="flex-1"
                disabled={
                  roomState !== "listening" ||
                  (!finalTranscript.trim() && !interimTranscript.trim())
                }
                onClick={() => void handleSubmitAnswer()}
              >
                <Send className="h-3.5 w-3.5" />
                Submit Answer
              </Button>
              <Button
                variant="secondary"
                size="sm"
                disabled={roomState !== "listening"}
                onClick={() => void handleSkipQuestion("user_skipped")}
              >
                <SkipForward className="h-3.5 w-3.5" />
                Skip
              </Button>
            </div>
          </Card>
        </div>
      </div>

      {/* Bottom Control Bar */}
      <div className="flex flex-wrap items-center justify-center gap-2.5 rounded-xl border border-olive/14 bg-olive px-4 py-3 text-cream">
        <button
          type="button"
          onClick={handleToggleMic}
          className="inline-flex h-10 items-center gap-1.5 rounded-lg bg-cream/12 px-3.5 text-xs font-semibold text-cream hover:bg-cream/20 cursor-pointer"
        >
          {micMuted ? <MicOff className="h-4 w-4 text-sage" /> : <Mic className="h-4 w-4 text-sage" />}
          {micMuted ? "Unmute" : "Mute"}
        </button>

        <button
          type="button"
          onClick={handleToggleCamera}
          className="inline-flex h-10 items-center gap-1.5 rounded-lg bg-cream/12 px-3.5 text-xs font-semibold text-cream hover:bg-cream/20 cursor-pointer"
        >
          {cameraMuted ? <CameraOff className="h-4 w-4 text-sage" /> : <Camera className="h-4 w-4 text-sage" />}
          {cameraMuted ? "Camera On" : "Camera Off"}
        </button>

        <button
          type="button"
          onClick={handleRepeatQuestion}
          className="inline-flex h-10 items-center gap-1.5 rounded-lg bg-cream/12 px-3.5 text-xs font-semibold text-cream hover:bg-cream/20 cursor-pointer"
        >
          <RotateCcw className="h-4 w-4 text-sage" />
          Repeat
        </button>

        {enableScreenShare && (
          <button
            type="button"
            onClick={() => void handleToggleScreenShare()}
            className="inline-flex h-10 items-center gap-1.5 rounded-lg bg-cream/12 px-3.5 text-xs font-semibold text-cream hover:bg-cream/20 cursor-pointer"
          >
            {screenActive ? (
              <MonitorOff className="h-4 w-4 text-sage" />
            ) : (
              <Monitor className="h-4 w-4 text-sage" />
            )}
            {screenActive ? "Stop Share" : "Share Screen"}
          </button>
        )}

        <button
          type="button"
          onClick={() => void handleEndInterview()}
          className="inline-flex h-10 items-center gap-1.5 rounded-lg bg-sage px-4 text-xs font-bold text-olive hover:bg-sage-soft cursor-pointer"
        >
          <Square className="h-3.5 w-3.5" />
          End Interview
        </button>
      </div>
      </div>
    </div>
  );
}
