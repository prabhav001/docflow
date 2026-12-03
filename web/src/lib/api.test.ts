import { describe, expect, it } from "vitest";
import { toHealthStatus } from "./api";

describe("toHealthStatus", () => {
  it("is ready on 200", () => {
    expect(toHealthStatus(200)).toBe("ready");
  });

  it("is unavailable on 503", () => {
    expect(toHealthStatus(503)).toBe("unavailable");
  });

  it("is unavailable when the request failed", () => {
    expect(toHealthStatus(null)).toBe("unavailable");
  });
});
