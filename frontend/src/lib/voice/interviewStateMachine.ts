/**
 * Strict finite state machine for the real-time AI voice interview session.
 * Prevents invalid transitions (e.g., submitting answers while AI is speaking).
 */

export type InterviewRoomState =
  | "setup"
  | "requesting_permissions"
  | "preparing"
  | "interviewer_speaking"
  | "listening"
  | "processing_answer"
  | "generating_next_question"
  | "paused"
  | "question_skipped"
  | "completed"
  | "error";

export const ALLOWED_TRANSITIONS: Readonly<
  Record<InterviewRoomState, readonly InterviewRoomState[]>
> = {
  setup: ["requesting_permissions", "preparing"],
  requesting_permissions: ["setup", "preparing", "error"],
  preparing: ["interviewer_speaking", "listening", "error", "completed"],
  interviewer_speaking: [
    "listening",
    "paused",
    "completed",
    "error",
  ],
  listening: [
    "interviewer_speaking",
    "processing_answer",
    "question_skipped",
    "paused",
    "completed",
    "error",
  ],
  processing_answer: [
    "generating_next_question",
    "completed",
    "listening",
    "error",
  ],
  generating_next_question: [
    "interviewer_speaking",
    "listening",
    "completed",
    "error",
  ],
  question_skipped: [
    "generating_next_question",
    "interviewer_speaking",
    "completed",
    "error",
  ],
  paused: [
    "interviewer_speaking",
    "listening",
    "generating_next_question",
    "completed",
    "setup",
  ],
  completed: ["setup"],
  error: ["setup", "requesting_permissions", "preparing", "listening", "completed"],
};

export function canTransition(
  from: InterviewRoomState,
  to: InterviewRoomState
): boolean {
  if (from === to) return true;
  return ALLOWED_TRANSITIONS[from].includes(to);
}

export function transitionInterviewState(
  from: InterviewRoomState,
  to: InterviewRoomState
): InterviewRoomState {
  return canTransition(from, to) ? to : from;
}
