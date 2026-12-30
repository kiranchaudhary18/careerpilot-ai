/**
 * Local browser media permission utilities.
 * Camera, microphone, and optional screen-share streams remain strictly local
 * inside the user's browser — never secretly recorded, stored, or uploaded.
 */

export type PermissionStateLabel = "idle" | "granted" | "denied" | "unsupported";

export interface MediaPermissionResult {
  cameraStream: MediaStream | null;
  micStream: MediaStream | null;
  cameraStatus: PermissionStateLabel;
  micStatus: PermissionStateLabel;
  errorMessage: string | null;
}

export async function requestCameraAndMic(options: {
  camera: boolean;
  microphone: boolean;
}): Promise<MediaPermissionResult> {
  if (typeof navigator === "undefined" || !navigator.mediaDevices?.getUserMedia) {
    return {
      cameraStream: null,
      micStream: null,
      cameraStatus: options.camera ? "unsupported" : "idle",
      micStatus: options.microphone ? "unsupported" : "idle",
      errorMessage: "Camera/microphone APIs are not supported in this browser.",
    };
  }

  let cameraStream: MediaStream | null = null;
  let micStream: MediaStream | null = null;
  let cameraStatus: PermissionStateLabel = options.camera ? "idle" : "idle";
  let micStatus: PermissionStateLabel = options.microphone ? "idle" : "idle";
  const errors: string[] = [];

  if (options.camera) {
    try {
      cameraStream = await navigator.mediaDevices.getUserMedia({ video: true });
      cameraStatus = "granted";
    } catch {
      cameraStatus = "denied";
      errors.push("Camera access denied. You can retry or continue with audio/text.");
    }
  }

  if (options.microphone) {
    try {
      micStream = await navigator.mediaDevices.getUserMedia({ audio: true });
      micStatus = "granted";
    } catch {
      micStatus = "denied";
      errors.push("Microphone access denied. You can retry or type your answers manually.");
    }
  }

  return {
    cameraStream,
    micStream,
    cameraStatus,
    micStatus,
    errorMessage: errors.length > 0 ? errors.join(" ") : null,
  };
}

export async function requestScreenShare(): Promise<{
  stream: MediaStream | null;
  errorMessage: string | null;
}> {
  if (typeof navigator === "undefined" || !navigator.mediaDevices?.getDisplayMedia) {
    return {
      stream: null,
      errorMessage: "Screen sharing is not supported in this browser.",
    };
  }
  try {
    const stream = await navigator.mediaDevices.getDisplayMedia({ video: true });
    return { stream, errorMessage: null };
  } catch {
    return {
      stream: null,
      errorMessage: "Screen sharing was cancelled or denied.",
    };
  }
}

export function stopMediaStream(stream: MediaStream | null | undefined): void {
  if (!stream) return;
  for (const track of stream.getTracks()) {
    try {
      track.stop();
    } catch {
      // Ignore already-ended tracks
    }
  }
}
