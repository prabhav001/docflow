import { expect, test } from "@playwright/test";

test("register, upload, watch it process, search it", async ({ page }) => {
  const email = `e2e-${Date.now()}@example.com`;
  const word = `zebrafish${Date.now()}`;

  await page.goto("/");
  await page.getByRole("button", { name: "New here? Create an account" }).click();
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("e2e-only-password");
  await page.getByRole("button", { name: "Create account" }).click();

  await page.getByRole("link", { name: "Upload", exact: true }).click();
  // A screenshot of a sentence: a real PNG with words the worker can only find by OCR.
  await page.evaluate((text) => {
    const canvas = document.createElement("canvas");
    canvas.width = 1600;
    canvas.height = 400;
    const context = canvas.getContext("2d")!;
    context.fillStyle = "white";
    context.fillRect(0, 0, 1600, 400);
    context.fillStyle = "black";
    context.font = "48px sans-serif";
    context.fillText("Laboratory notes about", 60, 140);
    context.fillText(text, 60, 260);
    canvas.toBlob((blob) => {
      const data = new DataTransfer();
      data.items.add(new File([blob!], "lab-notes.png", { type: "image/png" }));
      const input = document.querySelector<HTMLInputElement>('input[type="file"]')!;
      input.files = data.files;
      input.dispatchEvent(new Event("change", { bubbles: true }));
    }, "image/png");
  }, word);
  await expect(page.getByText("done", { exact: true })).toBeVisible();

  await page.getByRole("link", { name: "Documents" }).click();
  await expect(page.locator(".badge-ready")).toBeVisible({ timeout: 60_000 });

  // A reload keeps the session: the refresh cookie restores it.
  await page.reload();
  await expect(page.getByRole("link", { name: "lab-notes.png" })).toBeVisible();

  await page.getByRole("link", { name: "Search" }).click();
  await page.getByPlaceholder("Ask in your own words").fill(word);
  await page.getByRole("button", { name: "Search" }).click();
  await expect(page.locator(".hits mark").first()).toBeVisible();

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("button", { name: "Sign in" })).toBeVisible();
});
