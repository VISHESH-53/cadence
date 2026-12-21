import path from "node:path";
import { expect, test } from "@playwright/test";

const shotDir = process.env.E2E_SCREENSHOT_DIR;
const maybeShot = async (page: import("@playwright/test").Page, name: string) => {
  if (shotDir) await page.screenshot({ path: path.join(shotDir, name), fullPage: true });
};

test.describe("Cadence upgraded productivity suite", () => {
  test("calendar, my day, tasks natural date, projects, habits, goals, focus timer refresh persistence, command palette, and analytics score", async ({
    page,
  }) => {
    const serverErrors: string[] = [];
    page.on("response", (res) => {
      if (res.status() >= 500) serverErrors.push(`${res.status()} ${res.url()}`);
    });

    const email = `suite_${Date.now()}@example.com`;
    await page.goto("/register");
    await page.getByLabel("Full name").fill("Jordan Park");
    await page.getByLabel("Email address").fill(email);
    await page.getByLabel("Password", { exact: true }).fill("StrongSuite!2026");
    await page.getByLabel("Confirm password").fill("StrongSuite!2026");
    await page.locator("#accept-terms").click();
    await page.getByRole("button", { name: "Create account" }).click();
    await expect(page).toHaveURL(/\/dashboard/);

    // 1. Project + Milestone
    await page.getByRole("link", { name: "Projects" }).click();
    await expect(page).toHaveURL(/\/projects/);
    await page.getByRole("button", { name: "New project" }).click();
    await page.getByLabel("Project name").fill("Q1 Platform Upgrade");
    await page.getByRole("button", { name: "Create project" }).click();
    await expect(page.getByText("Q1 Platform Upgrade")).toBeVisible();

    // 2. Task via Quick Add with natural date preview
    await page.getByRole("button", { name: "Quick task" }).click();
    await page.getByRole("textbox", { name: "Task" }).fill("Ship calendar module tomorrow at 5 PM");
    await expect(page.getByText(/Due/)).toBeVisible();
    await page.getByRole("button", { name: "Add task" }).click();
    await page.getByRole("link", { name: "Tasks", exact: true }).click();
    await expect(page.getByText("Ship calendar module")).toBeVisible();

    // 3. Habit check-in
    await page.getByRole("link", { name: "Habits", exact: true }).click();
    await expect(page).toHaveURL(/\/habits/);
    await page.getByRole("button", { name: "New habit" }).click();
    await page.getByLabel("Habit name").fill("Daily Planning");
    await page.getByRole("button", { name: "Create habit" }).click();
    await expect(page.getByRole("link", { name: "Daily Planning" })).toBeVisible();

    // 4. Goal creation
    await page.getByRole("link", { name: "Goals", exact: true }).click();
    await expect(page).toHaveURL(/\/goals/);
    await page.getByRole("button", { name: "New goal" }).click();
    await page.getByLabel("Goal title").fill("Launch v2.0");
    await page.getByRole("button", { name: "Create goal" }).click();
    await expect(page.getByText("Launch v2.0")).toBeVisible();

    // 5. Calendar create event & switch views
    await page.getByRole("link", { name: "Calendar", exact: true }).click();
    await expect(page).toHaveURL(/\/calendar/);
    await page.getByRole("button", { name: "New event" }).click();
    await page.getByLabel("Title").fill("Sprint Kickoff");
    await page.getByRole("button", { name: "Create event" }).click();
    await expect(page.getByText("Sprint Kickoff")).toBeVisible();
    await maybeShot(page, "v2-calendar-week.png");
    await page.getByRole("button", { name: "agenda" }).click();
    await expect(page.getByText("Sprint Kickoff")).toBeVisible();

    // 6. My Day planner persists priorities
    await page.getByRole("link", { name: "My Day", exact: true }).click();
    await expect(page).toHaveURL(/\/my-day/);
    await page.getByPlaceholder("Priority #1").fill("Finish Calendar E2E");
    await page.getByRole("button", { name: "Save plan" }).click();
    await page.reload();
    await expect(page.getByPlaceholder("Priority #1")).toHaveValue("Finish Calendar E2E");
    await maybeShot(page, "v2-my-day.png");

    // 7. Focus timer survives page reload via server timestamps!
    await page.getByRole("link", { name: "Focus", exact: true }).click();
    await expect(page).toHaveURL(/\/focus/);
    await page.getByPlaceholder("Session focus label (optional)").fill("Deep architecture work");
    await page.getByRole("button", { name: "Start session" }).click();
    await expect(page.getByText("Deep architecture work").first()).toBeVisible();
    await page.reload();
    await expect(page.getByText("Deep architecture work").first()).toBeVisible();
    await maybeShot(page, "v2-focus.png");
    await page.getByRole("button", { name: "Complete" }).click();
    await expect(page.getByText("completed", { exact: true }).first()).toBeVisible();

    // 8. Global Command Palette search (live backend data)
    await page.getByRole("button", { name: "Open command palette" }).click();
    await page.getByLabel("Global search and command input").fill("Q1 Platform");
    await expect(page.getByRole("dialog").getByText("Q1 Platform Upgrade")).toBeVisible();
    await page.keyboard.press("Escape");

    // 9. Extended Analytics Productivity Score
    await page.getByRole("link", { name: "Analytics", exact: true }).click();
    await expect(page.getByText("Transparent Productivity Score")).toBeVisible();
    await maybeShot(page, "v2-analytics-score.png");

    expect(serverErrors).toEqual([]);
  });
});
