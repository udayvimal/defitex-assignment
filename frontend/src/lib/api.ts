// Dev server talks to Django on :8000; a production build is served by Django itself, so same origin.
export const API_URL =
  (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, "") ?? (import.meta.env.DEV ? "http://localhost:8000" : "");

const TOKEN_KEY = "hd.token";

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (t: string) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

export class ApiError extends Error {
  status: number;
  code: string;
  fields?: Record<string, string[]>;
  body: Record<string, unknown>;

  constructor(status: number, code: string, message: string, fields?: Record<string, string[]>, body: Record<string, unknown> = {}) {
    super(message);
    this.status = status;
    this.code = code;
    this.fields = fields;
    this.body = body;
  }
}

function headers(json: boolean): HeadersInit {
  const h: Record<string, string> = {};
  const token = tokenStore.get();
  if (token) h.Authorization = `Token ${token}`;
  if (json) h["Content-Type"] = "application/json";
  return h;
}

async function parseError(res: Response): Promise<ApiError> {
  let body: Record<string, unknown> = {};
  try {
    body = await res.json();
  } catch {
    /* non-JSON error page */
  }
  const detail =
    (body.detail as string) ||
    (res.status === 429 ? "Too many requests. Wait a few seconds." : `Request failed (${res.status}).`);
  if (res.status === 401) tokenStore.clear();
  return new ApiError(res.status, (body.error as string) || "error", detail, body.fields as Record<string, string[]>, body);
}

export async function api<T>(path: string, init: { method?: string; body?: unknown; form?: FormData } = {}): Promise<T> {
  const res = await fetch(API_URL + path, {
    method: init.method ?? (init.body || init.form ? "POST" : "GET"),
    headers: headers(!init.form),
    body: init.form ?? (init.body !== undefined ? JSON.stringify(init.body) : undefined),
  });
  if (!res.ok) throw await parseError(res);
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export function qs(params: Record<string, string | number | undefined | null>): string {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== "") p.set(k, String(v));
  const s = p.toString();
  return s ? `?${s}` : "";
}

export async function stream(path: string, body: unknown, onEvent: (e: Record<string, unknown>) => void, signal?: AbortSignal) {
  const res = await fetch(API_URL + path, { method: "POST", headers: headers(true), body: JSON.stringify(body), signal });
  if (!res.ok || !res.body) throw await parseError(res);
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let idx;
    while ((idx = buffer.indexOf("\n\n")) >= 0) {
      const chunk = buffer.slice(0, idx).trim();
      buffer = buffer.slice(idx + 2);
      if (chunk.startsWith("data:")) onEvent(JSON.parse(chunk.slice(5)));
    }
  }
}

export const DATA_CHANGED = "hd:data-changed";
export const notifyDataChanged = () => window.dispatchEvent(new Event(DATA_CHANGED));
