# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: frametest.spec.ts >> FrameTest AI End-to-End Browser QA >> full founder journey: auth, workspace, brand, product, brief, AI, approval, analytics, billing, feedback & logout
- Location: e2e\frametest.spec.ts:32:3

# Error details

```
Test timeout of 45000ms exceeded.
```

```
Error: locator.click: Test timeout of 45000ms exceeded.
Call log:
  - waiting for getByRole('button', { name: /create account/i })

```

# Page snapshot

```yaml
- generic [ref=e1]:
  - generic [ref=e2]:
    - generic [ref=e3]:
      - link "FrameTest.ai" [ref=e4] [cursor=pointer]:
        - /url: /
      - generic [ref=e12]:
        - paragraph [ref=e13]: FrameTest AI Studio
        - heading "One authentic product demo. Disciplined creative testing at scale." [level=2] [ref=e14]
        - paragraph [ref=e15]: Vary your opening hooks, captions, and calls-to-action across every key social format while keeping your product demonstration completely untouched.
      - generic [ref=e16]: Multi-tenant architecture · No credentials stored in client code
    - generic [ref=e22]:
      - generic [ref=e23]:
        - generic [ref=e24]: Brand Starter
        - heading "Create your brand workspace" [level=3] [ref=e26]
        - paragraph [ref=e27]: Includes 1 brand slot, 3 creative briefs per month, and 12 captioned MP4 exports.
      - generic [ref=e28]:
        - generic [ref=e29]:
          - generic [ref=e30]:
            - text: Full name
            - textbox "Full name" [required] [ref=e31]:
              - /placeholder: Jordan Patel
              - text: E2E Homeware Founder
          - generic [ref=e32]:
            - text: Brand / workspace name
            - textbox "Brand / workspace name" [ref=e33]:
              - /placeholder: Kestrel Homeware
          - generic [ref=e34]:
            - text: Work email
            - textbox "Work email" [required] [ref=e35]:
              - /placeholder: name@yourbrand.com
              - text: e2e-1798881749672-3329@example.com
          - generic [ref=e36]:
            - text: Password
            - textbox "Password" [active] [required] [ref=e37]:
              - /placeholder: Minimum 10 characters
              - text: StrongPassword!2026
            - generic [ref=e38]:
              - generic [ref=e39]: 10+ chars
              - generic [ref=e42]: Uppercase
              - generic [ref=e45]: Lowercase
              - generic [ref=e48]: Number
              - generic [ref=e51]: Symbol
          - button "Create workspace" [ref=e54] [cursor=pointer]
        - generic [ref=e55]:
          - text: Already have an account?
          - link "Log in" [ref=e56] [cursor=pointer]:
            - /url: /login
  - alert [ref=e57]
```

# Test source

```ts
  1   | import { expect, test } from "@playwright/test";
  2   | 
  3   | const PASSWORD = "StrongPassword!2026";
  4   | 
  5   | test.describe("FrameTest AI End-to-End Browser QA", () => {
  6   |   test("marketing landing page renders cleanly with no stale phase copy", async ({ page }) => {
  7   |     const consoleErrors: string[] = [];
  8   |     page.on("console", (msg) => {
  9   |       if (msg.type() === "error") consoleErrors.push(msg.text());
  10  |     });
  11  | 
  12  |     await page.goto("/");
  13  |     await expect(page.getByRole("heading", { level: 1 })).toContainText(/authentic/i);
  14  |     await expect(page.locator("body")).not.toContainText("Explore Phase 1 shell");
  15  |     await expect(page.locator("body")).not.toContainText("activates in Phase 6");
  16  |     await expect(page.locator("body")).not.toContainText("connected in Phase 7");
  17  | 
  18  |     // Ensure zero horizontal overflow
  19  |     const overflow = await page.evaluate(
  20  |       () => document.documentElement.scrollWidth > document.documentElement.clientWidth + 2
  21  |     );
  22  |     expect(overflow).toBeFalsy();
  23  |     expect(consoleErrors).toEqual([]);
  24  |   });
  25  | 
  26  |   test("unauthenticated access to protected route redirects to login", async ({ page }) => {
  27  |     await page.goto("/dashboard");
  28  |     await expect(page).toHaveURL(/\/login/);
  29  |     await expect(page.getByLabel(/email/i)).toBeVisible();
  30  |   });
  31  | 
  32  |   test("full founder journey: auth, workspace, brand, product, brief, AI, approval, analytics, billing, feedback & logout", async ({
  33  |     page,
  34  |     browserName,
  35  |   }, testInfo) => {
  36  |     // Run full mutating journey once on desktop project; mobile verifies layout & auth shell
  37  |     if (testInfo.project.name !== "desktop-chrome") {
  38  |       await page.goto("/login");
  39  |       await expect(page.getByLabel(/email/i)).toBeVisible();
  40  |       const overflow = await page.evaluate(
  41  |         () => document.documentElement.scrollWidth > document.documentElement.clientWidth + 2
  42  |       );
  43  |       expect(overflow).toBeFalsy();
  44  |       return;
  45  |     }
  46  | 
  47  |     void browserName;
  48  |     const unique = `${Date.now()}-${Math.floor(Math.random() * 10000)}`;
  49  |     const email = `e2e-${unique}@example.com`;
  50  |     const consoleErrors: string[] = [];
  51  |     const serverErrors: string[] = [];
  52  | 
  53  |     page.on("console", (msg) => {
  54  |       if (msg.type() === "error") consoleErrors.push(msg.text());
  55  |     });
  56  |     page.on("response", (res) => {
  57  |       if (res.status() >= 500 && !res.url().includes("/billing/checkout")) {
  58  |         serverErrors.push(`${res.status()} ${res.url()}`);
  59  |       }
  60  |     });
  61  | 
  62  |     // 1. Register new founder account
  63  |     await page.goto("/register");
  64  |     await page.getByLabel(/full name/i).fill("E2E Homeware Founder");
  65  |     await page.getByLabel(/email/i).fill(email);
  66  |     await page.getByLabel(/^password/i).fill(PASSWORD);
> 67  |     await page.getByRole("button", { name: /create account/i }).click();
      |                                                                 ^ Error: locator.click: Test timeout of 45000ms exceeded.
  68  | 
  69  |     await expect(page).toHaveURL(/\/dashboard/, { timeout: 15_000 });
  70  |     await expect(page.getByText(/Launch Checklist/i)).toBeVisible();
  71  |     await expect(page.getByText(/1 \/ 9 completed/i)).toBeVisible();
  72  | 
  73  |     // 2. Brand creation (/brands/new)
  74  |     await page.goto("/brands/new");
  75  |     await page.getByLabel(/brand name/i).fill("Kestrel Ceramic Studio");
  76  |     await page.getByRole("button", { name: /create brand/i }).click();
  77  |     await expect(page).toHaveURL(/\/brands/, { timeout: 15_000 });
  78  |     await expect(page.getByText("Kestrel Ceramic Studio")).toBeVisible();
  79  | 
  80  |     // 3. Product creation (/products)
  81  |     await page.goto("/products");
  82  |     await page.getByRole("button", { name: /add product|new product/i }).first().click();
  83  |     await page.getByLabel(/^sku/i).fill(`KST-${unique.slice(-5)}`);
  84  |     await page.getByLabel(/product name/i).fill("Pour-Over Carafe");
  85  |     await page.getByLabel(/verified facts/i).fill("Capacity: 900 ml\nMaterial: Borosilicate glass");
  86  |     await page.getByLabel(/approved claims/i).fill("Dishwasher safe glass carafe");
  87  |     await page.getByRole("button", { name: /save product|create product/i }).click();
  88  |     await expect(page.getByText("Pour-Over Carafe")).toBeVisible({ timeout: 15_000 });
  89  | 
  90  |     // 4. Verify onboarding progressed honestly to 3 / 9 (workspace + brand + product)
  91  |     await page.goto("/dashboard");
  92  |     await expect(page.getByText(/3 \/ 9 completed/i)).toBeVisible();
  93  | 
  94  |     // 5. Creative Projects: create brief & generate 3 grounded variations (via test mock provider)
  95  |     await page.goto("/projects");
  96  |     await page.getByLabel(/brief title|title/i).first().fill("Spring Launch Test");
  97  |     const objectiveInput = page.getByLabel(/campaign objective|objective/i).first();
  98  |     if ((await objectiveInput.count()) > 0) {
  99  |       await objectiveInput.fill("Product awareness");
  100 |     }
  101 |     await page.getByRole("button", { name: /create brief/i }).click();
  102 |     await expect(page.getByText("Spring Launch Test")).toBeVisible({ timeout: 15_000 });
  103 | 
  104 |     await page.getByRole("button", { name: /generate.*variation/i }).first().click();
  105 |     await expect(page.getByText(/Variation 1/i).first()).toBeVisible({ timeout: 15_000 });
  106 | 
  107 |     // 6. Verify Library, Approvals, Analytics, and Settings render cleanly
  108 |     await page.goto("/library");
  109 |     await expect(page.getByRole("heading", { name: /Video Library/i })).toBeVisible();
  110 | 
  111 |     await page.goto("/approvals");
  112 |     await expect(page.getByRole("heading", { name: /Approvals/i })).toBeVisible();
  113 | 
  114 |     await page.goto("/analytics");
  115 |     await expect(page.getByRole("heading", { name: /Analytics/i })).toBeVisible();
  116 |     await expect(page.getByText(/No imported performance metrics yet/i)).toBeVisible();
  117 | 
  118 |     await page.goto("/settings");
  119 |     await expect(page.getByRole("heading", { name: /Settings/i })).toBeVisible();
  120 |     await expect(page.getByText(/Billing & Plan/i)).toBeVisible();
  121 |     await expect(page.getByText(/Usage \(/i)).toBeVisible();
  122 | 
  123 |     // 7. Submit Pilot Feedback on dashboard
  124 |     await page.goto("/dashboard");
  125 |     await page.getByLabel(/notes/i).fill("Smooth onboarding flow for our ceramic brand.");
  126 |     await page.getByRole("button", { name: /submit feedback/i }).click();
  127 |     await expect(page.getByText(/Feedback saved to your workspace/i)).toBeVisible();
  128 | 
  129 |     // 8. Sign out and verify redirect back to /login
  130 |     await page.getByRole("button", { name: /sign out/i }).first().click();
  131 |     await expect(page).toHaveURL(/\/login/, { timeout: 15_000 });
  132 | 
  133 |     // 9. Log back in cleanly
  134 |     await page.getByLabel(/email/i).fill(email);
  135 |     await page.getByLabel(/password/i).fill(PASSWORD);
  136 |     await page.getByRole("button", { name: /sign in|log in/i }).click();
  137 |     await expect(page).toHaveURL(/\/dashboard/, { timeout: 15_000 });
  138 |     await expect(page.getByText(/completed/i).first()).toBeVisible();
  139 | 
  140 |     expect(serverErrors).toEqual([]);
  141 |     expect(consoleErrors.filter((e) => !e.includes("favicon"))).toEqual([]);
  142 |   });
  143 | });
  144 | 
```