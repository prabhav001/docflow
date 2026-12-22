import { afterEach, expect, it, vi } from "vitest";
import { api, refreshSession } from "./client";

afterEach(() => vi.unstubAllGlobals());

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

it("sends only one refresh when several callers ask at once", async () => {
  const fetch = vi.fn(async () => json(200, { access_token: "t" }));
  vi.stubGlobal("fetch", fetch);
  vi.stubGlobal("navigator", {});
  await Promise.all([refreshSession(), refreshSession(), refreshSession()]);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("refreshes once and retries after a 401", async () => {
  const fetch = vi
    .fn()
    .mockResolvedValueOnce(json(401, {}))
    .mockResolvedValueOnce(json(200, { access_token: "fresh" }))
    .mockResolvedValueOnce(json(200, { ok: true }));
  vi.stubGlobal("fetch", fetch);
  vi.stubGlobal("navigator", {});
  await expect(api("/v1/documents")).resolves.toEqual({ ok: true });
  expect(fetch.mock.calls[2]?.[1].headers.Authorization).toBe("Bearer fresh");
});

it("surfaces the problem detail", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => json(409, { detail: "Already exists" })));
  await expect(api("/v1/documents")).rejects.toThrow("Already exists");
});
