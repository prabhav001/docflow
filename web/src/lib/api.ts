export const API_URL: string = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export type HealthStatus = "checking" | "ready" | "unavailable";

/** Map a /readyz response to a UI status. Exported for unit tests. */
export function toHealthStatus(httpStatus: number | null): HealthStatus {
  if (httpStatus === null) return "unavailable";
  return httpStatus === 200 ? "ready" : "unavailable";
}

export async function fetchReadiness(signal?: AbortSignal): Promise<HealthStatus> {
  try {
    const resp = await fetch(`${API_URL}/readyz`, { signal });
    return toHealthStatus(resp.status);
  } catch {
    return toHealthStatus(null);
  }
}
