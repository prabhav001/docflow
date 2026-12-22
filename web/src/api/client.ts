import { API_URL } from "../lib/api";
import type { components } from "./schema";

type Schemas = components["schemas"];
export type TokenResponse = Schemas["TokenResponse"];
export type Me = Schemas["MeResponse"];
export type Workspace = Schemas["WorkspaceOut"];
export type DocumentOut = Schemas["DocumentOut"];
export type DocumentDetail = Schemas["DocumentDetail"];
export type DocumentPage = Schemas["DocumentPage"];
export type DocumentStatus = DocumentOut["status"];
export type UploadResponse = Schemas["UploadResponse"];
export type SearchResponse = Schemas["SearchResponse"];
export type SearchMode = SearchResponse["mode"];
export type SnippetPart = Schemas["SnippetPart"];

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

// The access token lives only in memory; the refresh token is an httpOnly cookie
// that scripts cannot read.
let accessToken: string | null = null;
let workspaceId: string | null = null;
let onSignedOut: () => void = () => {};
let refreshing: Promise<TokenResponse | null> | null = null;

export function setWorkspace(id: string | null): void {
  workspaceId = id;
}

export function setSignedOutHandler(handler: () => void): void {
  onSignedOut = handler;
}

async function requestRefresh(): Promise<TokenResponse | null> {
  const response = await fetch(`${API_URL}/v1/auth/refresh`, {
    method: "POST",
    credentials: "include",
  });
  if (!response.ok) return null;
  return (await response.json()) as TokenResponse;
}

/**
 * Refresh tokens are single-use, so two concurrent refreshes would look like
 * token theft and end the session. One at a time, across tabs where supported.
 */
export function refreshSession(): Promise<TokenResponse | null> {
  refreshing ??= (async () => {
    try {
      const locks = globalThis.navigator?.locks;
      const result = locks
        ? await locks.request("docflow-refresh", requestRefresh)
        : await requestRefresh();
      accessToken = result?.access_token ?? null;
      return result;
    } finally {
      refreshing = null;
    }
  })();
  return refreshing;
}

interface Options {
  method?: string;
  body?: unknown;
}

export async function api<T>(path: string, options: Options = {}): Promise<T> {
  const send = () => {
    const headers: Record<string, string> = {};
    if (accessToken) headers.Authorization = `Bearer ${accessToken}`;
    if (workspaceId) headers["X-Workspace-Id"] = workspaceId;
    if (options.body !== undefined) headers["Content-Type"] = "application/json";
    return fetch(`${API_URL}${path}`, {
      method: options.method ?? "GET",
      headers,
      credentials: "include",
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
    });
  };

  let response = await send();
  const isAuthCall = path.startsWith("/v1/auth/login") || path.startsWith("/v1/auth/register");
  if (response.status === 401 && !isAuthCall) {
    if (await refreshSession()) response = await send();
    if (response.status === 401) onSignedOut();
  }
  if (!response.ok) {
    const problem = (await response.json().catch(() => ({}))) as { detail?: string };
    throw new ApiError(response.status, problem.detail ?? `Request failed (${response.status})`);
  }
  return (response.status === 204 ? undefined : await response.json()) as T;
}

export async function signIn(
  kind: "login" | "register",
  email: string,
  password: string,
): Promise<TokenResponse> {
  const result = await api<TokenResponse>(`/v1/auth/${kind}`, {
    method: "POST",
    body: { email, password },
  });
  accessToken = result.access_token;
  return result;
}

export async function signOut(): Promise<void> {
  await api<void>("/v1/auth/logout", { method: "POST" }).catch(() => {});
  accessToken = null;
  workspaceId = null;
}
