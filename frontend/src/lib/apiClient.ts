import type { ApiErrorBody } from "./apiTypes";

export const HOUSEHOLD_STORAGE_KEY = "purvai.household";
const API_BASE = "/api/v1";
const UUID_V4_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

export class ApiError extends Error {
  readonly code: string;
  readonly status: number;
  readonly requestId?: string;
  readonly retryAfterSeconds?: number;

  constructor(
    message: string,
    code: string,
    status: number,
    requestId?: string,
    retryAfterSeconds?: number
  ) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
    this.requestId = requestId;
    this.retryAfterSeconds = retryAfterSeconds;
  }
}

export function getOrCreateDemoHouseholdId(): string {
  try {
    const existing = window.localStorage.getItem(HOUSEHOLD_STORAGE_KEY);
    if (existing && UUID_V4_RE.test(existing)) {
      return existing.toLowerCase();
    }
    const created = window.crypto.randomUUID().toLowerCase();
    window.localStorage.setItem(HOUSEHOLD_STORAGE_KEY, created);
    return created;
  } catch {
    return "00000000-0000-4000-8000-000000000001";
  }
}

function parseJsonSafely(text: string): unknown {
  if (!text) return null;
  try {
    return JSON.parse(text) as unknown;
  } catch {
    return null;
  }
}

function toApiError(response: Response, parsed: unknown): ApiError {
  const body = parsed as ApiErrorBody | null;
  const err = body?.error;
  const code = err?.code ?? `HTTP_${response.status}`;
  const message = err?.message ?? `Request failed with status ${response.status}.`;
  const retryRaw = response.headers.get("Retry-After");
  const retryParsed = retryRaw ? Number.parseInt(retryRaw, 10) : Number.NaN;
  const retryAfter = Number.isFinite(retryParsed) ? retryParsed : undefined;
  return new ApiError(message, code, response.status, err?.request_id, retryAfter);
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const url = `${API_BASE}${path.startsWith("/") ? path : `/${path}`}`;
  const householdId = getOrCreateDemoHouseholdId();
  const response = await fetch(url, {
    ...init,
    headers: {
      Accept: "application/json",
      "X-Purvai-Household": householdId,
      ...init?.headers,
    },
  });

  const parsed = parseJsonSafely(await response.text());
  if (!response.ok) throw toApiError(response, parsed);
  return parsed as T;
}

export function apiJson<T>(
  path: string,
  method: "POST" | "PUT" | "DELETE",
  body: unknown
): Promise<T> {
  return apiFetch<T>(path, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}
