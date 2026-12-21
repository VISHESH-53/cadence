import path from "node:path";
import { expect, test } from "@playwright/test";

const shotDir = process.env.E2E_SCREENSHOT_DIR;
const maybeShot = async (page: import("@playwright/test").Page, name: string) => {
  if (shotDir) {
    await page.screenshot({ path: path.join(shotDir, name), fullPage: true });
  }
};

test.describe("Cadence end-to-end flows", () => {
  test("unauthenticated redirect, register, create tracker, log progress, analytics, mobile responsive, and sign out", async ({
    page,
  }) => {
    const serverErrors: string[] = [];
    page.on("response", (res) => {
      if (res.status() >= 500) serverErrors.push(`${res.status()} ${res.url()}`);
    });
    const email = `e2e_${Date.now()}@example.com`;

    // 1. Visiting protected route redirects to /login
    await page.goto("/dashboard");
    await expect(page).toHaveURL(/\/login/);
    await expect(page.getByRole("heading", { name: "Sign in to Cadence" })).toBeVisible();
    await maybeShot(page, "01-login.png");

    // 2. Register a new account
    await page.getByRole("link", { name: "Create one" }).click();
    await expect(page).toHaveURL(/\/register/);
    await page.getByLabel("Full name").fill("Taylor Reed");
    await page.getByLabel("Email address").fill(email);
    await page.getByLabel("Password", { exact: true }).fill("StrongE2EPass!2026");
    await page.getByLabel("Confirm password").fill("StrongE2EPass!2026");
    await page.locator("#accept-terms").click();
    await maybeShot(page, "02-register.png");
    await page.getByRole("button", { name: "Create account" }).click();

    // 3. Lands on real database-backed dashboard with 0 trackers
    await expect(page).toHaveURL(/\/dashboard/);
    await expect(page.getByRole("heading", { name: /Welcome back, Taylor/ })).toBeVisible();
    await expect(page.getByText("No trackers yet")).toBeVisible();

    // 4. Create a tracker
    await page.getByRole("button", { name: "Create your first tracker" }).click();
    await page.getByLabel("Title").fill("Ship Cadence v1.0");
    await page.getByLabel("Description").fill("End-to-end launch checklist tracker");
    await page.getByLabel("Metric unit").selectOption("count");
    await page.getByLabel("Target").fill("10");
    await page.getByLabel("Starting value").fill("2");
    await page.getByLabel("Deadline").fill("2026-12-28");
    await page.getByRole("button", { name: "Create tracker" }).click();

    await expect(page.getByText("Tracker created.")).toBeVisible();
    await expect(page.getByRole("link", { name: "Ship Cadence v1.0" })).toBeVisible();
    await expect(page.getByText('Created tracker "Ship Cadence v1.0".')).toBeVisible();
    await page.waitForTimeout(400);
    await maybeShot(page, "03-dashboard.png");

    // 5. Visit Trackers & log progress
    await page.getByRole("link", { name: "Trackers" }).click();
    await expect(page).toHaveURL(/\/trackers/);
    await expect(page.getByRole("link", { name: "Ship Cadence v1.0" })).toBeVisible();
    await page.getByRole("button", { name: "Log progress for Ship Cadence v1.0" }).click();
    await page.getByLabel("Amount to add").fill("3");
    await page.getByLabel("Note (optional)").fill("Completed auth & API integration");
    await page.getByRole("button", { name: "Save entry" }).click();
    await expect(page.getByText("50%", { exact: true })).toBeVisible();
    await maybeShot(page, "04-trackers.png");

    // 6. Open tracker detail and verify immutable history persists across reload
    await page.getByRole("link", { name: "Ship Cadence v1.0" }).click();
    await expect(page).toHaveURL(/\/trackers\/.+/);
    await page.reload();
    await expect(page.getByText("Completed auth & API integration")).toBeVisible();
    await maybeShot(page, "05-tracker-detail.png");

    // 7. Analytics & Activity reflect real data
    await page.getByRole("link", { name: "Analytics" }).click();
    await expect(page).toHaveURL(/\/analytics/);
    await expect(page.getByRole("heading", { name: "Analytics" })).toBeVisible();
    await page.getByRole("button", { name: "Trackers", exact: true }).click();
    await expect(page.getByText("Weekly comparison")).toBeVisible();
    await page.waitForTimeout(400);
    await maybeShot(page, "06-analytics.png");

    await page.getByRole("link", { name: "Activity" }).click();
    await expect(page).toHaveURL(/\/activity/);
    await expect(page.getByText(/Logged progress on "Ship Cadence v1.0"/)).toBeVisible();

    // 8. Check mobile responsiveness (no horizontal overflow)
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("/dashboard");
    await expect(page.getByRole("button", { name: "Open navigation menu" })).toBeVisible();
    await page.waitForTimeout(300);
    await maybeShot(page, "07-mobile-dashboard.png");
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth > document.documentElement.clientWidth
    );
    expect(overflow).toBe(false);

    // 9. Ensure zero auth tokens are stored in localStorage or sessionStorage
    const storageDump = await page.evaluate(() => ({
      local: Object.keys(window.localStorage),
      session: Object.keys(window.sessionStorage),
    }));
    expect(storageDump.local.join(" ")).not.toMatch(/token|password|jwt|refresh/i);
    expect(storageDump.session.join(" ")).not.toMatch(/token|password|jwt|refresh/i);

    // 10. Sign out & confirm wrong password error handling
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.getByRole("button", { name: "Open account menu" }).click();
    await page.getByRole("menuitem", { name: "Sign out" }).click();
    await expect(page).toHaveURL(/\/login/);

    await page.getByLabel("Email address").fill(email);
    await page.getByLabel("Password", { exact: true }).fill("WrongPass!999");
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(
      page.getByRole("alert").filter({ hasText: /Invalid email or password/i })
    ).toBeVisible();
    expect(serverErrors).toEqual([]);
  });
});
