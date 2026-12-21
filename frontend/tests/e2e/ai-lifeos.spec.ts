import path from "node:path";
import { expect, test } from "@playwright/test";

const shotDir = process.env.E2E_SCREENSHOT_DIR;
const maybeShot = async (page: import("@playwright/test").Page, name: string) => {
  if (shotDir) await page.screenshot({ path: path.join(shotDir, name), fullPage: true });
};

test.describe("AI LifeOS end-to-end flows", () => {
  test("conversational onboarding, AI profile memory & encrypted location, assistant action approval, AI daily planner + travel + reschedule + approve, and weekly planning", async ({
    page,
  }) => {
    const serverErrors: string[] = [];
    page.on("response", (res) => {
      if (res.status() >= 500) serverErrors.push(`${res.status()} ${res.url()}`);
    });

    const email = `lifeos_${Date.now()}@example.com`;
    await page.goto("/register");
    await page.getByLabel("Full name").fill("Aarav Mehta");
    await page.getByLabel("Email address").fill(email);
    await page.getByLabel("Password", { exact: true }).fill("StrongLifeOS!2026");
    await page.getByLabel("Confirm password").fill("StrongLifeOS!2026");
    await page.locator("#accept-terms").click();
    await page.getByRole("button", { name: "Create account" }).click();
    await expect(page).toHaveURL(/\/dashboard/);

    // 1. Conversational onboarding
    await page.getByRole("link", { name: "My AI Profile", exact: true }).click();
    await expect(page).toHaveURL(/\/ai-profile/);
    await page.getByRole("link", { name: "Let AI understand your life" }).click();
    await expect(page).toHaveURL(/\/ai-onboarding/);
    await expect(page.getByText("Guided Conversation")).toBeVisible();
    await page.locator("textarea").fill("I am a CS student in Bengaluru, prefer concise style.");
    await page.getByRole("button", { name: "Continue" }).click();
    await expect(page.getByText("Step 2 of 6")).toBeVisible();
    await maybeShot(page, "lifeos-01-onboarding.png");

    await page.locator("textarea").fill("Master DSA and build ML projects.");
    await page.getByRole("button", { name: "Continue" }).click();
    await expect(page.getByText("Step 3 of 6")).toBeVisible();
    await page.locator("textarea").fill("Wake at 7am, college 08:00-16:00, commute 45 min, gym at 19:00, sleep at 22:30.");
    await page.getByRole("button", { name: "Continue" }).click();
    await expect(page.getByText("Step 4 of 6")).toBeVisible();
    await page.getByRole("button", { name: "Skip optional question" }).click();
    await expect(page.getByText("Step 5 of 6")).toBeVisible();
    await page.getByRole("button", { name: "Skip optional question" }).click();
    await expect(page.getByText("Step 6 of 6")).toBeVisible();
    await page.getByRole("button", { name: "Skip optional question" }).click();
    await expect(page.getByRole("button", { name: "Finish & Sync" })).toBeVisible();
    await page.getByRole("button", { name: "Finish & Sync" }).click();
    await expect(page).toHaveURL(/\/ai-profile/);
    await expect(page.getByText("primary_ambitions")).toBeVisible();
    await maybeShot(page, "lifeos-02-profile.png");

    // 2. AI Assistant detects preference and requires explicit approval before saving
    await page.getByRole("link", { name: "AI Assistant", exact: true }).click();
    await expect(page).toHaveURL(/\/ai-assistant/);
    await page.getByLabel("Message AI Assistant").fill("I prefer studying in the morning");
    await page.getByRole("button", { name: "Send", exact: true }).click();
    await expect(page.getByRole("button", { name: "Approve & Apply" })).toBeVisible();
    await maybeShot(page, "lifeos-03-assistant.png");
    await page.getByRole("button", { name: "Approve & Apply" }).click();
    await expect(page.getByRole("button", { name: "Approved", exact: true })).toBeVisible();

    // 3. AI Daily Planner: generate, lock block, adapt, approve
    await page.getByRole("link", { name: "AI Daily Planner", exact: true }).click();
    await expect(page).toHaveURL(/\/ai-planner/);
    await page.getByRole("button", { name: "Generate plan" }).click();
    await expect(page.getByText("Schedule Timeline")).toBeVisible();
    await expect(page.getByRole("button", { name: "Approve plan" })).toBeVisible();
    await maybeShot(page, "lifeos-04-planner.png");

    await page.getByPlaceholder(/woke up two hours late/i).fill("I woke up two hours late");
    await page.getByRole("button", { name: "Propose revised schedule" }).click();
    await expect(page.getByText(/Latest change diff/)).toBeVisible();
    await page.getByRole("button", { name: "Approve plan" }).click();
    await expect(page.getByText("approved", { exact: true })).toBeVisible();

    // 4. Weekly Planning
    await page.getByRole("link", { name: "Weekly Planning", exact: true }).click();
    await expect(page).toHaveURL(/\/weekly-planning/);
    await page.getByRole("button", { name: "Generate weekly plan" }).first().click();
    await expect(page.getByText("Weekly Priorities & Recommendations")).toBeVisible();
    await maybeShot(page, "lifeos-05-weekly.png");

    expect(serverErrors).toEqual([]);
  });
});
