# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: frametest.spec.ts >> FrameTest AI End-to-End Browser QA >> marketing landing page renders cleanly with no stale phase copy
- Location: e2e\frametest.spec.ts:6:3

# Error details

```
Error: expect(received).toEqual(expected) // deep equality

- Expected  - 1
+ Received  + 3

- Array []
+ Array [
+   "Failed to load resource: the server responded with a status of 404 (Not Found)",
+ ]
```

# Page snapshot

```yaml
- generic [active] [ref=e1]:
  - generic [ref=e2]:
    - banner [ref=e3]:
      - generic [ref=e4]:
        - link "FrameTest.ai" [ref=e5] [cursor=pointer]:
          - /url: ""
        - link "Open workspace" [ref=e13] [cursor=pointer]:
          - /url: dashboard
    - main [ref=e14]:
      - generic [ref=e18]:
        - generic [ref=e19]:
          - generic [ref=e20]: Built for e-commerce & homeware brands
          - heading "Test more ad variations. Keep the real product demo 100% authentic." [level=1] [ref=e22]: Test more ad variations.Keep the real product demo 100% authentic.
          - paragraph [ref=e23]:
            - text: FrameTest AI turns your existing product demonstration footage into multiple captioned, approval-ready video ads by systematically varying the
            - strong [ref=e24]: opening hook
            - text: ","
            - strong [ref=e25]: captions
            - text: ", and"
            - strong [ref=e26]: CTA
            - text: — never inventing product capabilities.
          - generic [ref=e27]:
            - link "Create your brand workspace" [ref=e28] [cursor=pointer]:
              - /url: register
            - link "Log in" [ref=e29] [cursor=pointer]:
              - /url: login
          - paragraph [ref=e30]: 1 brand · 12 captioned exports / month · 3 product creative briefs / month
        - generic [ref=e32]:
          - generic [ref=e33]:
            - generic [ref=e34]: Illustrative Composition Pipeline
            - generic [ref=e37]:
              - generic [ref=e38]: 9:16
              - generic [ref=e39]: 4:5
              - generic [ref=e40]: 1:1
              - generic [ref=e41]: 16:9
          - generic [ref=e42]:
            - generic [ref=e43]:
              - generic [ref=e44]: 1 · Opening Hook (Swapped)
              - generic [ref=e47]:
                - generic [ref=e48]:
                  - generic [ref=e49]: HOOK A · Everyday friction
                  - generic [ref=e50]: 00:00 — 00:03
                - paragraph [ref=e51]: “Still wiping spills off the countertop every morning?”
              - generic [ref=e52]:
                - generic [ref=e53]:
                  - generic [ref=e54]: HOOK B · Material proof
                  - generic [ref=e55]: 00:00 — 00:03
                - paragraph [ref=e56]: “Stoneware crafted for daily pours, not display shelves.”
              - generic [ref=e57]:
                - generic [ref=e58]:
                  - generic [ref=e59]: HOOK C · Direct outcome
                  - generic [ref=e60]: 00:00 — 00:03
                - paragraph [ref=e61]: “Watch how evenly this gooseneck spout controls the flow.”
            - generic [ref=e62]:
              - generic [ref=e63]: 2 · Source Product Demo (Locked)
              - generic [ref=e68]:
                - generic [ref=e69]:
                  - generic [ref=e70]: IMMUTABLE TRACK
                  - generic [ref=e71]: SHA-256 VERIFIED
                - generic [ref=e72]:
                  - paragraph [ref=e76]: Original demonstration preserved frame-for-frame
                  - paragraph [ref=e77]: No synthetic product transformations, invented functions, or fake claims.
                - generic [ref=e78]: + Synchronized, safe-area-aware captions overlaid
            - generic [ref=e79]:
              - generic [ref=e80]: 3 · CTA Card (Swapped)
              - generic [ref=e86]:
                - generic [ref=e87]:
                  - generic [ref=e88]:
                    - generic [ref=e89]: CTA A
                    - paragraph [ref=e90]: See the collection
                  - generic [ref=e91]:
                    - generic [ref=e92]: CTA B
                    - paragraph [ref=e93]: Explore sizes & finishes
                  - generic [ref=e94]:
                    - generic [ref=e95]: CTA C
                    - paragraph [ref=e96]: Shop everyday essentials
                - generic [ref=e97]: Export MP4 · Approval required
          - paragraph [ref=e98]: Powered by our four-layer Remotion + FFmpeg rendering pipeline with SHA-256 source verification and approval gating.
      - generic [ref=e100]:
        - generic [ref=e101]:
          - paragraph [ref=e102]: Workflow
          - heading "Built around repeatability, not guesswork" [level=2] [ref=e103]
          - paragraph [ref=e104]: Turn one strong shoot into a disciplined monthly creative testing cadence without compromising brand accuracy.
        - generic [ref=e105]:
          - generic [ref=e106]:
            - generic [ref=e107]:
              - generic [ref=e108]: "01"
              - heading "Upload one authentic product demo" [level=3] [ref=e113]
            - paragraph [ref=e115]: Start with the real footage your homeware or e-commerce brand already filmed. Your source clip is checksummed and never altered to fabricate features.
          - generic [ref=e116]:
            - generic [ref=e117]:
              - generic [ref=e118]: "02"
              - heading "Create grounded hooks, captions & CTAs" [level=3] [ref=e123]
            - paragraph [ref=e125]: Supply verified product facts and prohibited claims. Our Gemini creative pipeline drafts opening hooks, captions, and calls-to-action grounded strictly in what is true.
          - generic [ref=e126]:
            - generic [ref=e127]:
              - generic [ref=e128]: "03"
              - heading "Review, approve, and export to test" [level=3] [ref=e134]
            - paragraph [ref=e136]: Route variations through a structured approval queue, then export captioned MP4s across 9:16, 4:5, 1:1, and 16:9 formats ready for creative testing.
      - generic [ref=e139]:
        - generic [ref=e140]:
          - generic [ref=e141]: Core Principle
          - heading "Your product already proves itself. We never fabricate what isn’t there." [level=2] [ref=e145]
          - paragraph [ref=e146]: Homeware and e-commerce shoppers spot misleading AI ads immediately. FrameTest AI is architected so every creative brief pairs your original video demo with an explicit list of verified facts and prohibited claims before a single frame is exported.
        - generic [ref=e147]:
          - generic [ref=e148]:
            - heading "Original footage locked" [level=3] [ref=e151]
            - paragraph [ref=e152]: Source demonstration clips are stored immutably with SHA-256 verification.
          - generic [ref=e153]:
            - heading "Verified facts only" [level=3] [ref=e156]
            - paragraph [ref=e157]: AI prompts are constrained strictly to brand-approved product details.
          - generic [ref=e158]:
            - heading "Human sign-off gate" [level=3] [ref=e161]
            - paragraph [ref=e162]: Nothing leaves the approval queue without explicit brand review.
          - generic [ref=e163]:
            - heading "Multi-tenant isolation" [level=3] [ref=e166]
            - paragraph [ref=e167]: Workspace boundaries keep brands, briefs, and assets cleanly separated.
      - generic [ref=e169]:
        - generic [ref=e170]:
          - paragraph [ref=e171]: Commercial Offer
          - heading "Focused for one brand today. Ready for agencies tomorrow." [level=2] [ref=e172]
          - paragraph [ref=e173]: Starter and Agency entitlements are enforced by the backend and synchronized via Stripe webhooks once live Price IDs are configured.
        - generic [ref=e174]:
          - generic [ref=e175]:
            - generic [ref=e176]:
              - generic [ref=e177]:
                - generic [ref=e178]: Initial Offer
                - generic [ref=e179]: starter
              - heading "Brand Starter" [level=3] [ref=e180]
              - paragraph [ref=e181]: Designed for a single e-commerce or homeware brand running structured creative tests each month.
            - generic [ref=e182]:
              - list [ref=e183]:
                - listitem [ref=e184]:
                  - generic [ref=e187]: 1 brand per subscription
                - listitem [ref=e188]:
                  - generic [ref=e191]: 12 captioned video exports per month
                - listitem [ref=e192]:
                  - generic [ref=e195]: 3 product creative briefs per month
                - listitem [ref=e196]:
                  - generic [ref=e199]: Multiple opening hook, caption & CTA variations per demo
                - listitem [ref=e200]:
                  - generic [ref=e203]: 1 dedicated brand approval queue
              - link "Create workspace" [ref=e205] [cursor=pointer]:
                - /url: register
          - generic [ref=e206]:
            - generic [ref=e207]:
              - generic [ref=e208]:
                - generic [ref=e209]: Future Plan
                - generic [ref=e210]: agency
              - heading "Agency" [level=3] [ref=e211]
              - paragraph [ref=e212]: Architected into the data model from day one to support teams managing multiple client review streams.
            - generic [ref=e213]:
              - list [ref=e214]:
                - listitem [ref=e215]:
                  - generic [ref=e218]: 5 separate approval queues
                - listitem [ref=e219]:
                  - generic [ref=e222]: Isolated review permissions per client stream
                - listitem [ref=e223]:
                  - generic [ref=e226]: Multi-brand creative library foundation
                - listitem [ref=e227]:
                  - generic [ref=e230]: Higher monthly brief and export entitlements (TBD)
              - generic [ref=e231]:
                - button "Planned for future release" [disabled]
    - contentinfo [ref=e232]:
      - generic [ref=e233]:
        - generic [ref=e234]:
          - generic [ref=e235]: FrameTest.ai
          - generic [ref=e241]:
            - link "Dashboard" [ref=e242] [cursor=pointer]:
              - /url: dashboard
            - link "Log in" [ref=e243] [cursor=pointer]:
              - /url: login
            - link "Register" [ref=e244] [cursor=pointer]:
              - /url: register
            - generic [ref=e245]: Authenticity-first ad testing
        - paragraph [ref=e246]: FrameTest AI — Keep your original product demonstration footage untouched while testing grounded opening hooks, synchronized captions, and CTAs.
  - alert [ref=e247]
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
> 23  |     expect(consoleErrors).toEqual([]);
      |                           ^ Error: expect(received).toEqual(expected) // deep equality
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
  67  |     await page.getByRole("button", { name: /create account/i }).click();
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
```