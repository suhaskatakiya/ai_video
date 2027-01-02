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
        - navigation [ref=e12]:
          - link "How it works" [ref=e13] [cursor=pointer]:
            - /url: "#how-it-works"
          - link "Authenticity" [ref=e14] [cursor=pointer]:
            - /url: "#authenticity"
          - link "Pricing model" [ref=e15] [cursor=pointer]:
            - /url: "#pricing"
        - generic [ref=e16]:
          - link "Log in" [ref=e17] [cursor=pointer]:
            - /url: login
          - link "Open workspace" [ref=e18] [cursor=pointer]:
            - /url: dashboard
    - main [ref=e19]:
      - generic [ref=e23]:
        - generic [ref=e24]:
          - generic [ref=e25]: Built for e-commerce & homeware brands
          - heading "Test more ad variations. Keep the real product demo 100% authentic." [level=1] [ref=e27]: Test more ad variations.Keep the real product demo 100% authentic.
          - paragraph [ref=e28]:
            - text: FrameTest AI turns your existing product demonstration footage into multiple captioned, approval-ready video ads by systematically varying the
            - strong [ref=e29]: opening hook
            - text: ","
            - strong [ref=e30]: captions
            - text: ", and"
            - strong [ref=e31]: CTA
            - text: — never inventing product capabilities.
          - generic [ref=e32]:
            - link "Create your brand workspace" [ref=e33] [cursor=pointer]:
              - /url: register
            - link "Log in" [ref=e34] [cursor=pointer]:
              - /url: login
          - paragraph [ref=e35]: 1 brand · 12 captioned exports / month · 3 product creative briefs / month
        - generic [ref=e37]:
          - generic [ref=e38]:
            - generic [ref=e39]: Illustrative Composition Pipeline
            - generic [ref=e42]:
              - generic [ref=e43]: 9:16
              - generic [ref=e44]: 4:5
              - generic [ref=e45]: 1:1
              - generic [ref=e46]: 16:9
          - generic [ref=e47]:
            - generic [ref=e48]:
              - generic [ref=e49]: 1 · Opening Hook (Swapped)
              - generic [ref=e52]:
                - generic [ref=e53]:
                  - generic [ref=e54]: HOOK A · Everyday friction
                  - generic [ref=e55]: 00:00 — 00:03
                - paragraph [ref=e56]: “Still wiping spills off the countertop every morning?”
              - generic [ref=e57]:
                - generic [ref=e58]:
                  - generic [ref=e59]: HOOK B · Material proof
                  - generic [ref=e60]: 00:00 — 00:03
                - paragraph [ref=e61]: “Stoneware crafted for daily pours, not display shelves.”
              - generic [ref=e62]:
                - generic [ref=e63]:
                  - generic [ref=e64]: HOOK C · Direct outcome
                  - generic [ref=e65]: 00:00 — 00:03
                - paragraph [ref=e66]: “Watch how evenly this gooseneck spout controls the flow.”
            - generic [ref=e67]:
              - generic [ref=e68]: 2 · Source Product Demo (Locked)
              - generic [ref=e73]:
                - generic [ref=e74]:
                  - generic [ref=e75]: IMMUTABLE TRACK
                  - generic [ref=e76]: SHA-256 VERIFIED
                - generic [ref=e77]:
                  - paragraph [ref=e81]: Original demonstration preserved frame-for-frame
                  - paragraph [ref=e82]: No synthetic product transformations, invented functions, or fake claims.
                - generic [ref=e83]: + Synchronized, safe-area-aware captions overlaid
            - generic [ref=e84]:
              - generic [ref=e85]: 3 · CTA Card (Swapped)
              - generic [ref=e91]:
                - generic [ref=e92]:
                  - generic [ref=e93]:
                    - generic [ref=e94]: CTA A
                    - paragraph [ref=e95]: See the collection
                  - generic [ref=e96]:
                    - generic [ref=e97]: CTA B
                    - paragraph [ref=e98]: Explore sizes & finishes
                  - generic [ref=e99]:
                    - generic [ref=e100]: CTA C
                    - paragraph [ref=e101]: Shop everyday essentials
                - generic [ref=e102]: Export MP4 · Approval required
          - paragraph [ref=e103]: Powered by our four-layer Remotion + FFmpeg rendering pipeline with SHA-256 source verification and approval gating.
      - generic [ref=e105]:
        - generic [ref=e106]:
          - paragraph [ref=e107]: Workflow
          - heading "Built around repeatability, not guesswork" [level=2] [ref=e108]
          - paragraph [ref=e109]: Turn one strong shoot into a disciplined monthly creative testing cadence without compromising brand accuracy.
        - generic [ref=e110]:
          - generic [ref=e111]:
            - generic [ref=e112]:
              - generic [ref=e113]: "01"
              - heading "Upload one authentic product demo" [level=3] [ref=e118]
            - paragraph [ref=e120]: Start with the real footage your homeware or e-commerce brand already filmed. Your source clip is checksummed and never altered to fabricate features.
          - generic [ref=e121]:
            - generic [ref=e122]:
              - generic [ref=e123]: "02"
              - heading "Create grounded hooks, captions & CTAs" [level=3] [ref=e128]
            - paragraph [ref=e130]: Supply verified product facts and prohibited claims. Our Gemini creative pipeline drafts opening hooks, captions, and calls-to-action grounded strictly in what is true.
          - generic [ref=e131]:
            - generic [ref=e132]:
              - generic [ref=e133]: "03"
              - heading "Review, approve, and export to test" [level=3] [ref=e139]
            - paragraph [ref=e141]: Route variations through a structured approval queue, then export captioned MP4s across 9:16, 4:5, 1:1, and 16:9 formats ready for creative testing.
      - generic [ref=e144]:
        - generic [ref=e145]:
          - generic [ref=e146]: Core Principle
          - heading "Your product already proves itself. We never fabricate what isn’t there." [level=2] [ref=e150]
          - paragraph [ref=e151]: Homeware and e-commerce shoppers spot misleading AI ads immediately. FrameTest AI is architected so every creative brief pairs your original video demo with an explicit list of verified facts and prohibited claims before a single frame is exported.
        - generic [ref=e152]:
          - generic [ref=e153]:
            - heading "Original footage locked" [level=3] [ref=e156]
            - paragraph [ref=e157]: Source demonstration clips are stored immutably with SHA-256 verification.
          - generic [ref=e158]:
            - heading "Verified facts only" [level=3] [ref=e161]
            - paragraph [ref=e162]: AI prompts are constrained strictly to brand-approved product details.
          - generic [ref=e163]:
            - heading "Human sign-off gate" [level=3] [ref=e166]
            - paragraph [ref=e167]: Nothing leaves the approval queue without explicit brand review.
          - generic [ref=e168]:
            - heading "Multi-tenant isolation" [level=3] [ref=e171]
            - paragraph [ref=e172]: Workspace boundaries keep brands, briefs, and assets cleanly separated.
      - generic [ref=e174]:
        - generic [ref=e175]:
          - paragraph [ref=e176]: Commercial Offer
          - heading "Focused for one brand today. Ready for agencies tomorrow." [level=2] [ref=e177]
          - paragraph [ref=e178]: Starter and Agency entitlements are enforced by the backend and synchronized via Stripe webhooks once live Price IDs are configured.
        - generic [ref=e179]:
          - generic [ref=e180]:
            - generic [ref=e181]:
              - generic [ref=e182]:
                - generic [ref=e183]: Initial Offer
                - generic [ref=e184]: starter
              - heading "Brand Starter" [level=3] [ref=e185]
              - paragraph [ref=e186]: Designed for a single e-commerce or homeware brand running structured creative tests each month.
            - generic [ref=e187]:
              - list [ref=e188]:
                - listitem [ref=e189]:
                  - generic [ref=e192]: 1 brand per subscription
                - listitem [ref=e193]:
                  - generic [ref=e196]: 12 captioned video exports per month
                - listitem [ref=e197]:
                  - generic [ref=e200]: 3 product creative briefs per month
                - listitem [ref=e201]:
                  - generic [ref=e204]: Multiple opening hook, caption & CTA variations per demo
                - listitem [ref=e205]:
                  - generic [ref=e208]: 1 dedicated brand approval queue
              - link "Create workspace" [ref=e210] [cursor=pointer]:
                - /url: register
          - generic [ref=e211]:
            - generic [ref=e212]:
              - generic [ref=e213]:
                - generic [ref=e214]: Future Plan
                - generic [ref=e215]: agency
              - heading "Agency" [level=3] [ref=e216]
              - paragraph [ref=e217]: Architected into the data model from day one to support teams managing multiple client review streams.
            - generic [ref=e218]:
              - list [ref=e219]:
                - listitem [ref=e220]:
                  - generic [ref=e223]: 5 separate approval queues
                - listitem [ref=e224]:
                  - generic [ref=e227]: Isolated review permissions per client stream
                - listitem [ref=e228]:
                  - generic [ref=e231]: Multi-brand creative library foundation
                - listitem [ref=e232]:
                  - generic [ref=e235]: Higher monthly brief and export entitlements (TBD)
              - generic [ref=e236]:
                - button "Planned for future release" [disabled]
    - contentinfo [ref=e237]:
      - generic [ref=e238]:
        - generic [ref=e239]:
          - generic [ref=e240]: FrameTest.ai
          - generic [ref=e246]:
            - link "Dashboard" [ref=e247] [cursor=pointer]:
              - /url: dashboard
            - link "Log in" [ref=e248] [cursor=pointer]:
              - /url: login
            - link "Register" [ref=e249] [cursor=pointer]:
              - /url: register
            - generic [ref=e250]: Authenticity-first ad testing
        - paragraph [ref=e251]: FrameTest AI — Keep your original product demonstration footage untouched while testing grounded opening hooks, synchronized captions, and CTAs.
  - alert [ref=e252]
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