/**
 * Centralized HTTP + SSE client for the FastAPI CareerPilot AI backend.
 *
 * - Reads NEXT_PUBLIC_API_URL (default http://localhost:8000).
 * - Attaches Bearer JWT from localStorage when available.
 * - Never silently falls back to mock or sample data on failure.
 */

const TOKEN_STORAGE_KEY = "cp_access_token";
export const AUTH_UNAUTHORIZED_EVENT = "careerpilot:unauthorized";

// Per-token GET cache & in-flight deduplication (cleared on mutations, logout, and 401).
const _getCache = new Map<string, { expiresAt: number; data: unknown }>();
const _inFlightGets = new Map<string, Promise<unknown>>();

export function invalidateApiCache(pathPrefix?: string): void {
  if (!pathPrefix) {
    _getCache.clear();
    return;
  }
  for (const key of Array.from(_getCache.keys())) {
    if (key.includes(pathPrefix)) {
      _getCache.delete(key);
    }
  }
}

export function getApiBaseUrl(): string {
  const configured = process.env.NEXT_PUBLIC_API_URL?.trim();
  if (!configured) {
    return "http://localhost:8000";
  }
  if (configured === "/" || configured.toLowerCase() === "same-origin") {
    return "";
  }
  return configured.replace(/\/+$/, "");
}

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token: string | null): void {
  if (typeof window === "undefined") return;
  try {
    invalidateApiCache();
    _inFlightGets.clear();
    if (token) {
      window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      window.localStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  } catch {
    // Ignore storage errors (private browsing restrictions)
  }
}

export class ApiError extends Error {
  status: number;
  details?: unknown;
  retryAfterSeconds?: number;
  quotaType?: string;

  constructor(
    message: string,
    status: number,
    details?: unknown,
    retryAfterSeconds?: number,
    quotaType?: string
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.details = details;
    this.retryAfterSeconds = retryAfterSeconds;
    this.quotaType = quotaType;
  }
}

function buildErrorMessage(payload: unknown, fallback: string): string {
  if (payload && typeof payload === "object") {
    const rec = payload as Record<string, unknown>;
    if (typeof rec.message === "string" && rec.message.trim()) {
      if (Array.isArray(rec.errors) && rec.errors.length > 0) {
        const first = rec.errors[0] as Record<string, unknown>;
        if (first && typeof first.msg === "string") {
          const loc = Array.isArray(first.loc) ? first.loc.filter((x) => x !== "body").join(".") : "";
          return loc ? `${rec.message}: ${loc} — ${first.msg}` : `${rec.message}: ${first.msg}`;
        }
      }
      return rec.message;
    }
    if (typeof rec.detail === "string" && rec.detail.trim()) {
      return rec.detail;
    }
  }
  return fallback;
}

function handleUnauthorized(status: number, skipAuthRedirect?: boolean): void {
  if (status === 401 && !skipAuthRedirect && typeof window !== "undefined") {
    setStoredToken(null);
    window.dispatchEvent(new CustomEvent(AUTH_UNAUTHORIZED_EVENT));
  }
}

export interface RequestOptions {
  method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
  body?: unknown;
  headers?: Record<string, string>;
  skipAuth?: boolean;
  skipAuthRedirect?: boolean;
  signal?: AbortSignal;
  /** Optional client-side TTL cache duration in ms for idempotent GET requests. */
  cacheTtlMs?: number;
}

export async function apiRequest<T>(
  path: string,
  options: RequestOptions = {}
): Promise<T> {
  const {
    method = "GET",
    body,
    headers = {},
    skipAuth = false,
    skipAuthRedirect = false,
    signal,
    cacheTtlMs = 0,
  } = options;
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const url = `${getApiBaseUrl()}${normalizedPath}`;
  const token = skipAuth ? null : getStoredToken();
  const tokenScope = token ? token.slice(-16) : "anon";
  const cacheKey = `${tokenScope}::${url}`;

  if (method !== "GET") {
    invalidateApiCache();
  } else if (!signal) {
    if (cacheTtlMs > 0) {
      const cached = _getCache.get(cacheKey);
      if (cached && cached.expiresAt > Date.now()) {
        return cached.data as T;
      }
    }
    const existing = _inFlightGets.get(cacheKey);
    if (existing) {
      return existing as Promise<T>;
    }
  }

  const reqHeaders = new Headers(headers);
  if (token) {
    reqHeaders.set("Authorization", `Bearer ${token}`);
  }

  let fetchBody: BodyInit | undefined;
  if (body instanceof FormData || body instanceof URLSearchParams) {
    fetchBody = body;
  } else if (body !== undefined) {
    if (!reqHeaders.has("Content-Type")) {
      reqHeaders.set("Content-Type", "application/json");
    }
    fetchBody = JSON.stringify(body);
  }

  const execute = async (): Promise<T> => {
    let response: Response;
    try {
      response = await fetch(url, {
        method,
        headers: reqHeaders,
        body: fetchBody,
        signal,
      });
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        throw err;
      }
      throw new ApiError(
        `Unable to reach backend API${getApiBaseUrl() ? ` at ${getApiBaseUrl()}` : ""}. Make sure the FastAPI server is running.`,
        0
      );
    }

    const contentType = response.headers.get("content-type") || "";
    const isJson = contentType.includes("application/json");
    const payload = isJson
      ? await response.json().catch(() => null)
      : await response.text().catch(() => null);

    if (!response.ok) {
      handleUnauthorized(response.status, skipAuthRedirect);
      const retryHeader = response.headers.get("retry-after");
      const parsedHeader = retryHeader ? Number.parseInt(retryHeader, 10) : NaN;
      const payloadRec =
        payload && typeof payload === "object" ? (payload as Record<string, unknown>) : null;
      const retryAfterSeconds =
        Number.isFinite(parsedHeader) && parsedHeader > 0
          ? parsedHeader
          : typeof payloadRec?.retry_after_seconds === "number"
          ? payloadRec.retry_after_seconds
          : undefined;
      const quotaType =
        typeof payloadRec?.quota_type === "string" ? payloadRec.quota_type : undefined;

      throw new ApiError(
        buildErrorMessage(payload, `Request failed with status ${response.status}`),
        response.status,
        payload,
        retryAfterSeconds,
        quotaType
      );
    }

    if (method === "GET" && cacheTtlMs > 0) {
      _getCache.set(cacheKey, { expiresAt: Date.now() + cacheTtlMs, data: payload });
    }
    return payload as T;
  };

  if (method === "GET" && !signal) {
    const promise = execute().finally(() => {
      _inFlightGets.delete(cacheKey);
    });
    _inFlightGets.set(cacheKey, promise);
    return promise;
  }

  return execute();
}

export async function apiDownloadBlob(
  path: string,
  fallbackFilename: string
): Promise<void> {
  const url = `${getApiBaseUrl()}${path.startsWith("/") ? path : `/${path}`}`;
  const reqHeaders = new Headers();
  const token = getStoredToken();
  if (token) {
    reqHeaders.set("Authorization", `Bearer ${token}`);
  }

  let response: Response;
  try {
    response = await fetch(url, { method: "GET", headers: reqHeaders });
  } catch {
    throw new ApiError(
      `Unable to reach backend API${getApiBaseUrl() ? ` at ${getApiBaseUrl()}` : ""}.`,
      0
    );
  }

  if (!response.ok) {
    handleUnauthorized(response.status, false);
    const contentType = response.headers.get("content-type") || "";
    const payload = contentType.includes("application/json")
      ? await response.json().catch(() => null)
      : null;
    throw new ApiError(
      buildErrorMessage(payload, `Download failed with status ${response.status}`),
      response.status,
      payload
    );
  }

  const blob = await response.blob();
  const disposition = response.headers.get("content-disposition") || "";
  const match = disposition.match(/filename="?([^"]+)"?/i);
  const filename = match?.[1] || fallbackFilename;

  const objectUrl = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = objectUrl;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(objectUrl);
}

export type AssistantStreamEvent =
  | { event: "status"; message: string }
  | { event: "tool"; tool_name: string; status: string }
  | { event: "delta"; content: string }
  | { event: "done"; conversation_id: string }
  | { event: "error"; message: string };

export async function streamAssistantChatSSE(
  payload: { message: string; conversation_id?: string | null },
  onEvent: (evt: AssistantStreamEvent) => void,
  signal?: AbortSignal
): Promise<void> {
  const url = `${getApiBaseUrl()}/api/v1/assistant/chat/stream`;
  const headers = new Headers({
    "Content-Type": "application/json",
    Accept: "text/event-stream",
  });
  const token = getStoredToken();
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  let response: Response;
  try {
    response = await fetch(url, {
      method: "POST",
      headers,
      body: JSON.stringify(payload),
      signal,
    });
  } catch {
    throw new ApiError(
      `Unable to reach assistant streaming endpoint${getApiBaseUrl() ? ` at ${getApiBaseUrl()}` : ""}.`,
      0
    );
  }

  if (!response.ok) {
    handleUnauthorized(response.status, false);
    const errPayload = await response.json().catch(() => null);
    throw new ApiError(
      buildErrorMessage(errPayload, `Stream failed with status ${response.status}`),
      response.status,
      errPayload
    );
  }

  if (!response.body) {
    throw new ApiError("Streaming response body was empty.", 502);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const blocks = buffer.split("\n\n");
    buffer = blocks.pop() || "";

    for (const block of blocks) {
      for (const line of block.split("\n")) {
        const trimmed = line.trim();
        if (!trimmed.startsWith("data:")) continue;
        const rawJson = trimmed.slice(5).trim();
        if (!rawJson) continue;
        try {
          const parsed = JSON.parse(rawJson) as AssistantStreamEvent;
          onEvent(parsed);
        } catch {
          // Skip malformed SSE frame
        }
      }
    }
  }
}

export function formatUserInitials(fullName?: string | null): string {
  if (!fullName || !fullName.trim()) return "CP";
  const parts = fullName.trim().split(/\s+/);
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}
