import { expect, test } from "@playwright/test";

const PASSWORD = "StrongPassword!2026";

test.describe("FrameTest AI End-to-End Browser QA", () => {
  test("marketing landing page renders cleanly with no stale phase copy", async ({ page }) => {
    const consoleErrors: string[] = [];
    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });

    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1 })).toContainText(/authentic/i);
    await expect(page.locator("body")).not.toContainText("Explore Phase 1 shell");
    await expect(page.locator("body")).not.toContainText("activates in Phase 6");
    await expect(page.locator("body")).not.toContainText("connected in Phase 7");

    // Ensure zero horizontal overflow
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth > document.documentElement.clientWidth + 2
    );
    expect(overflow).toBeFalsy();
    expect(consoleErrors).toEqual([]);
  });

  test("unauthenticated access to protected route redirects to login", async ({ page }) => {
    await page.goto("/dashboard");
    await expect(page).toHaveURL(/\/login/);
    await expect(page.getByLabel(/email/i)).toBeVisible();
  });

  test("full founder journey: auth, workspace, brand, product, brief, AI, approval, analytics, billing, feedback & logout", async ({
    page,
    browserName,
  }, testInfo) => {
    // Run full mutating journey once on desktop project; mobile verifies layout & auth shell
    if (testInfo.project.name !== "desktop-chrome") {
      await page.goto("/login");
      await expect(page.getByLabel(/email/i)).toBeVisible();
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth > document.documentElement.clientWidth + 2
      );
      expect(overflow).toBeFalsy();
      return;
    }

    void browserName;
    const unique = `${Date.now()}-${Math.floor(Math.random() * 10000)}`;
    const email = `e2e-${unique}@example.com`;
    const consoleErrors: string[] = [];
    const serverErrors: string[] = [];

    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });
    page.on("response", (res) => {
      if (res.status() >= 500 && !res.url().includes("/billing/checkout")) {
        serverErrors.push(`${res.status()} ${res.url()}`);
      }
    });

    // 1. Register new founder account
    await page.goto("/register");
    await page.getByLabel(/full name/i).fill("E2E Homeware Founder");
    await page.getByLabel(/brand \/ workspace name/i).fill("Kestrel Studio WS");
    await page.getByLabel(/work email/i).fill(email);
    await page.getByLabel(/^password/i).fill(PASSWORD);
    await page.getByRole("button", { name: /^create workspace$/i }).click();

    await expect(page).toHaveURL(/\/dashboard/, { timeout: 15_000 });
    await expect(page.getByText(/Launch Checklist/i)).toBeVisible();
    await expect(page.getByText(/1 \/ 9 completed/i)).toBeVisible();

    // 2. Brand creation (/brands/new)
    await page.goto("/brands/new");
    await page.getByLabel(/brand name/i).fill("Kestrel Ceramic Studio");
    await page.getByRole("button", { name: /create brand/i }).click();
    await expect(page).toHaveURL(/\/brands/, { timeout: 15_000 });
    await expect(page.getByText("Kestrel Ceramic Studio")).toBeVisible();

    // 3. Product creation (/products)
    await page.goto("/products");
    await page.getByRole("button", { name: /add product|new product/i }).first().click();
    await page.getByLabel(/^sku/i).fill(`KST-${unique.slice(-5)}`);
    await page.getByLabel(/product name/i).fill("Pour-Over Carafe");
    await page.getByLabel(/verified facts/i).fill("Capacity: 900 ml\nMaterial: Borosilicate glass");
    await page.getByLabel(/approved claims/i).fill("Dishwasher safe glass carafe");
    await page.getByRole("button", { name: /save product|create product/i }).click();
    await expect(page.getByText("Pour-Over Carafe")).toBeVisible({ timeout: 15_000 });

    // 4. Verify onboarding progressed honestly to 3 / 9 (workspace + brand + product)
    await page.goto("/dashboard");
    await expect(page.getByText(/3 \/ 9 completed/i)).toBeVisible();

    // 5. Creative Projects: create brief & generate 3 grounded variations (via test mock provider)
    await page.goto("/projects");
    await page.getByLabel(/brief title|title/i).first().fill("Spring Launch Test");
    const objectiveInput = page.getByLabel(/campaign objective|objective/i).first();
    if ((await objectiveInput.count()) > 0) {
      await objectiveInput.fill("Product awareness");
    }
    await page.getByRole("button", { name: /create brief/i }).click();
    await expect(page.getByText("Spring Launch Test")).toBeVisible({ timeout: 15_000 });

    await page.getByRole("button", { name: /generate.*variation/i }).first().click();
    await expect(page.getByText(/Variation 1/i).first()).toBeVisible({ timeout: 15_000 });

    // 6. Verify Library, Approvals, Analytics, and Settings render cleanly
    await page.goto("/library");
    await expect(page.getByRole("heading", { name: /Video Library/i })).toBeVisible();

    await page.goto("/approvals");
    await expect(page.getByRole("heading", { name: /Approvals/i })).toBeVisible();

    await page.goto("/analytics");
    await expect(page.getByRole("heading", { name: /Analytics/i })).toBeVisible();
    await expect(page.getByText(/No imported performance metrics yet/i)).toBeVisible();

    await page.goto("/settings");
    await expect(page.getByRole("heading", { name: /Settings/i })).toBeVisible();
    await expect(page.getByText(/Billing & Plan/i)).toBeVisible();
    await expect(page.getByText(/Usage \(/i)).toBeVisible();

    // 7. Submit Pilot Feedback on dashboard
    await page.goto("/dashboard");
    await page.getByLabel(/notes/i).fill("Smooth onboarding flow for our ceramic brand.");
    await page.getByRole("button", { name: /submit feedback/i }).click();
    await expect(page.getByText(/Feedback saved to your workspace/i)).toBeVisible();

    // 8. Sign out and verify redirect back to /login
    await page.getByRole("button", { name: /sign out/i }).first().click();
    await expect(page).toHaveURL(/\/login/, { timeout: 15_000 });

    // 9. Log back in cleanly
    await page.getByLabel(/email/i).fill(email);
    await page.getByLabel(/password/i).fill(PASSWORD);
    await page.getByRole("button", { name: /sign in|log in/i }).click();
    await expect(page).toHaveURL(/\/dashboard/, { timeout: 15_000 });
    await expect(page.getByText(/completed/i).first()).toBeVisible();

    expect(serverErrors).toEqual([]);
    expect(consoleErrors.filter((e) => !e.includes("favicon"))).toEqual([]);
  });
});
