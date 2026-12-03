import { expect, test } from "@playwright/test";
import path from "path";

const ARTIFACT_DIR =
  process.env.PLAYWRIGHT_ARTIFACT_DIR || path.resolve(__dirname, "..", "test-results");

test("Full visual-first judge journey, 390px mobile check, and screenshots", async ({ page }) => {
  test.setTimeout(180_000);
  await page.setViewportSize({ width: 1280, height: 860 });

  // 1. Overview
  await page.goto("/");
  await expect(page.getByRole("banner").getByText("CreatorRevenue AI")).toBeVisible();
  await expect(page.getByText(/SIMULATION · LearnLab/i)).toBeVisible();
  await expect(page.getByText("Storefront Conversion Funnel")).toBeVisible({
    timeout: 45_000,
  });
  await expect(page.getByText("Bot vs Organic Traffic")).toBeVisible();
  await expect(page.getByText("Net Profit per Round")).toBeVisible();
  await page.waitForTimeout(1200);
  await page.screenshot({
    path: path.join(ARTIFACT_DIR, "overview_v2.png"),
    fullPage: true,
  });

  const nav = page.getByRole("navigation", { name: "Primary navigation" });

  // 2. AI Runs -> 7-stage horizontal pipeline -> Run -> Approve -> Apply -> Measure + Closed-Loop Recommendation
  await nav.getByRole("link", { name: "AI Runs", exact: true }).click();
  await expect(page.getByText("Closed-Loop Decision Pipeline")).toBeVisible();
  await expect(page.getByRole("button", { name: /1\. Observe/i })).toBeVisible();
  await expect(page.getByRole("button", { name: /7\. Measure/i })).toBeVisible();

  await page.getByRole("button", { name: /Run AI Optimization/i }).first().click();
  await expect(page.getByRole("button", { name: /Review & Approve Change/i })).toBeVisible({
    timeout: 60_000,
  });

  await page.getByRole("button", { name: /Review & Approve Change/i }).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.getByRole("button", { name: /Confirm & Apply to Sandbox/i }).click();

  await expect(page.getByText("Simulated A/B Outcome")).toBeVisible({ timeout: 20_000 });
  await expect(
    page.getByText(/Winner: (New Price|Original Price)|Inconclusive — not enough evidence/i)
  ).toBeVisible({ timeout: 45_000 });
  await expect(page.getByText("Closed-Loop Agent Recommendation")).toBeVisible();
  await page.mouse.move(0, 0);
  await page.screenshot({
    path: path.join(ARTIFACT_DIR, "runs_v2.png"),
    fullPage: true,
  });

  // 3. Storefront -> Price History -> Before/After -> Rollback v2 -> v3
  await nav.getByRole("link", { name: "Storefront", exact: true }).click();
  await expect(page.getByText("Price History Across Storefront Versions")).toBeVisible();
  await expect(page.getByText(/Current Version: v2/i)).toBeVisible();
  await page.getByRole("button", { name: /Rollback v2/i }).click();
  await expect(page.getByText(/Current Version: v3/i)).toBeVisible({ timeout: 15_000 });
  await page.waitForTimeout(1200);
  await page.screenshot({
    path: path.join(ARTIFACT_DIR, "storefront_v2.png"),
    fullPage: true,
  });

  // 4. Benchmark -> Headline + Learning Curve + 95% CI ErrorBar + Collapsible Table
  await nav.getByRole("link", { name: "Benchmark", exact: true }).click();
  await expect(page.getByText("Measured Benchmark Findings")).toBeVisible();
  await expect(page.getByText(/Cumulative Net Profit Learning Curve/i)).toBeVisible();
  await expect(page.getByText(/95% Bootstrap CI vs Static/i)).toBeVisible();
  await page.waitForTimeout(1300);
  await page.screenshot({
    path: path.join(ARTIFACT_DIR, "benchmark_v2.png"),
    fullPage: true,
  });
  await page.getByRole("button", { name: /Inspect Full Table/i }).click();
  await expect(page.getByText(/E05 · Full System/i)).toBeVisible();

  // 5. Architecture -> System SVG diagram
  await nav.getByRole("link", { name: "Architecture", exact: true }).click();
  await expect(page.getByText("System Architecture Diagram")).toBeVisible();
  await expect
    .poll(
      () =>
        page
          .locator('img[src="/architecture.svg"]')
          .evaluate((img: HTMLImageElement) => img.complete && img.naturalWidth > 0),
      { timeout: 15_000 }
    )
    .toBe(true);
  await page.screenshot({
    path: path.join(ARTIFACT_DIR, "architecture_v2.png"),
    fullPage: true,
  });

  // 6. Mobile 390px horizontal scroll check
  await page.setViewportSize({ width: 390, height: 844 });
  for (const route of ["/", "/runs", "/storefront", "/benchmark", "/architecture"]) {
    await page.goto(route);
    await page.waitForTimeout(400);
    const hasHorizontalOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth + 1
    );
    expect(hasHorizontalOverflow).toBe(false);
  }
});
