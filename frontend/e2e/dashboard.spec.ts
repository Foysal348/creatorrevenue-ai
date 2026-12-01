import { expect, test } from "@playwright/test";

test("Full multi-page judge journey in incognito", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText("CreatorRevenue AI")).toBeVisible();
  await expect(page.getByText(/SIMULATION · LearnLab/i)).toBeVisible();

  await page.getByRole("link", { name: "AI Runs", exact: true }).click();
  await expect(page.getByText("AI Optimization Runs & Approval Gate")).toBeVisible();

  await page.getByRole("button", { name: /Run AI Optimization/i }).first().click();
  await expect(page.getByRole("button", { name: /Review & Approve Change/i })).toBeVisible({
    timeout: 15_000,
  });

  await page.getByRole("button", { name: /Review & Approve Change/i }).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.getByRole("button", { name: /Confirm & Apply to Sandbox/i }).click();
  await expect(page.getByText(/Simulated A\/B Outcome/i)).toBeVisible({ timeout: 15_000 });

  await page.getByRole("link", { name: "Storefront", exact: true }).click();
  await expect(page.getByText(/Current Version: v2/i)).toBeVisible();
  await page.getByRole("button", { name: /Rollback v2/i }).click();
  await expect(page.getByText(/Current Version: v3/i)).toBeVisible({ timeout: 15_000 });

  await page.getByRole("link", { name: "Benchmark", exact: true }).click();
  await expect(page.getByText(/Reproducible Core Benchmark/i)).toBeVisible();
  await expect(page.getByText("E05 · Full Hybrid System")).toBeVisible();
});
