import { expect, test } from "@playwright/test";

test("CreatorRevenue AI closed-loop vertical slice", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText("CreatorRevenue AI")).toBeVisible();
  await expect(page.getByText("SIMULATED STOREFRONT ENVIRONMENT")).toBeVisible();

  await page.getByRole("button", { name: /Run Optimization Cycle/i }).click();
  await expect(page.getByRole("button", { name: /Approve & Run Simulated A\/B Test/i })).toBeVisible({
    timeout: 15_000,
  });

  await page.getByRole("button", { name: /Approve & Run Simulated A\/B Test/i }).click();
  await expect(page.getByText(/Latest Simulated A\/B Experiment Result/i)).toBeVisible({
    timeout: 15_000,
  });
});
