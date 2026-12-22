import { describe, expect, it } from "vitest";
import { limiter, MAX_BYTES, sha256Hex, validateFile } from "./upload";

describe("validateFile", () => {
  it("accepts a small PDF", () => {
    expect(validateFile({ type: "application/pdf", size: 10 })).toBeNull();
  });

  it("rejects other types, empty files and files over 50 MB", () => {
    expect(validateFile({ type: "text/html", size: 10 })).toMatch(/Only PDF/);
    expect(validateFile({ type: "image/png", size: 0 })).toMatch(/empty/);
    expect(validateFile({ type: "image/png", size: MAX_BYTES + 1 })).toMatch(/50 MB/);
  });
});

it("hashes like sha256sum", async () => {
  const data = new TextEncoder().encode("abc").buffer as ArrayBuffer;
  expect(await sha256Hex(data)).toBe(
    "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
  );
});

it("never runs more than the limit at once, and runs everything", async () => {
  const run = limiter(3);
  let active = 0;
  let peak = 0;
  const results = await Promise.all(
    Array.from({ length: 10 }, (_, i) =>
      run(async () => {
        peak = Math.max(peak, ++active);
        await new Promise((r) => setTimeout(r, 2));
        active--;
        return i;
      }),
    ),
  );
  expect(peak).toBe(3);
  expect(results).toEqual([0, 1, 2, 3, 4, 5, 6, 7, 8, 9]);
});
