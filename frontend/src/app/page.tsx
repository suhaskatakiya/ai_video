import Link from "next/link";
import {
  ArrowRight,
  Check,
  CheckCircle2,
  Film,
  Layers,
  Lock,
  ShieldCheck,
  Sparkles,
  SlidersHorizontal,
} from "lucide-react";

import { LogoMark } from "@/components/brand/LogoMark";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Separator } from "@/components/ui/separator";

const HOOK_VARIATIONS = [
  {
    id: "HOOK A",
    time: "00:00 — 00:03",
    angle: "Everyday friction",
    copy: "“Still wiping spills off the countertop every morning?”",
  },
  {
    id: "HOOK B",
    time: "00:00 — 00:03",
    angle: "Material proof",
    copy: "“Stoneware crafted for daily pours, not display shelves.”",
  },
  {
    id: "HOOK C",
    time: "00:00 — 00:03",
    angle: "Direct outcome",
    copy: "“Watch how evenly this gooseneck spout controls the flow.”",
  },
];

const WORKFLOW_STEPS = [
  {
    number: "01",
    icon: Film,
    title: "Upload one authentic product demo",
    description:
      "Start with the real footage your homeware or e-commerce brand already filmed. Your source clip is checksummed and never altered to fabricate features.",
  },
  {
    number: "02",
    icon: Sparkles,
    title: "Create grounded hooks, captions & CTAs",
    description:
      "Supply verified product facts and prohibited claims. Our Gemini creative pipeline drafts opening hooks, captions, and calls-to-action grounded strictly in what is true.",
  },
  {
    number: "03",
    icon: CheckCircle2,
    title: "Review, approve, and export to test",
    description:
      "Route variations through a structured approval queue, then export captioned MP4s across 9:16, 4:5, 1:1, and 16:9 formats ready for creative testing.",
  },
];

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-background">
      {/* Header */}
      <header className="sticky top-0 z-40 border-b border-border/80 bg-background/90 backdrop-blur-md">
        <div className="container flex h-16 items-center justify-between gap-4">
          <Link href="/" className="focus-visible:outline-none">
            <LogoMark />
          </Link>

          <nav className="hidden items-center gap-8 text-sm font-medium text-muted-foreground md:flex">
            <a href="#how-it-works" className="transition-colors hover:text-foreground">
              How it works
            </a>
            <a href="#authenticity" className="transition-colors hover:text-foreground">
              Authenticity
            </a>
            <a href="#pricing" className="transition-colors hover:text-foreground">
              Pricing model
            </a>
          </nav>

          <div className="flex items-center gap-2.5">
            <Button variant="ghost" size="sm" asChild className="hidden sm:inline-flex">
              <Link href="/login">Log in</Link>
            </Button>
            <Button size="sm" asChild>
              <Link href="/dashboard">
                Open workspace
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </Button>
          </div>
        </div>
      </header>

      <main>
        {/* Hero */}
        <section className="relative overflow-hidden border-b border-border/80 bg-studio-grid">
          <div className="absolute inset-x-0 top-0 h-32 bg-gradient-to-b from-background to-transparent" />
          <div className="absolute inset-x-0 bottom-0 h-32 bg-gradient-to-t from-background to-transparent" />

          <div className="container relative py-20 sm:py-28 lg:py-32">
            <div className="mx-auto max-w-4xl text-center">
              <Badge variant="accent" className="mb-6 px-3.5 py-1 font-mono text-[11px]">
                <span className="h-1.5 w-1.5 rounded-full bg-signal" />
                Built for e-commerce &amp; homeware brands
              </Badge>

              <h1 className="font-display text-4xl font-semibold tracking-tight text-foreground sm:text-6xl sm:leading-[1.08]">
                Test more ad variations.
                <br />
                Keep the real product demo{" "}
                <span className="text-signal">100% authentic.</span>
              </h1>

              <p className="mx-auto mt-6 max-w-2xl text-lg leading-relaxed text-muted-foreground sm:text-xl">
                FrameTest AI turns your existing product demonstration footage into multiple
                captioned, approval-ready video ads by systematically varying the{" "}
                <strong className="font-medium text-foreground">opening hook</strong>,{" "}
                <strong className="font-medium text-foreground">captions</strong>, and{" "}
                <strong className="font-medium text-foreground">CTA</strong> — never inventing
                product capabilities.
              </p>

              <div className="mt-9 flex flex-wrap items-center justify-center gap-3.5">
                <Button size="lg" variant="accent" asChild>
                  <Link href="/register">
                    Create your brand workspace
                    <ArrowRight className="h-4 w-4" />
                  </Link>
                </Button>
                <Button size="lg" variant="outline" asChild>
                  <Link href="/login">Log in</Link>
                </Button>
              </div>

              <p className="mt-5 font-mono text-xs text-muted-foreground">
                1 brand · 12 captioned exports / month · 3 product creative briefs / month
              </p>
            </div>

            {/* Architecture Stripboard Diagram */}
            <div className="mx-auto mt-16 max-w-5xl animate-fade-up">
              <div className="rounded-3xl border border-border bg-card p-5 shadow-elevated sm:p-8">
                <div className="mb-5 flex flex-wrap items-center justify-between gap-3 border-b border-border pb-4">
                  <div className="flex items-center gap-2.5">
                    <span className="flex h-2.5 w-2.5 rounded-full bg-signal" />
                    <span className="font-mono text-xs font-medium uppercase tracking-wider text-foreground">
                      Illustrative Composition Pipeline
                    </span>
                  </div>
                  <div className="flex flex-wrap items-center gap-2 font-mono text-[11px] text-muted-foreground">
                    <span className="rounded-md border border-border bg-secondary px-2 py-0.5">
                      9:16
                    </span>
                    <span className="rounded-md border border-border bg-secondary px-2 py-0.5">
                      4:5
                    </span>
                    <span className="rounded-md border border-border bg-secondary px-2 py-0.5">
                      1:1
                    </span>
                    <span className="rounded-md border border-border bg-secondary px-2 py-0.5">
                      16:9
                    </span>
                  </div>
                </div>

                <div className="grid gap-4 lg:grid-cols-12">
                  {/* Column 1: Opening Hooks */}
                  <div className="space-y-2.5 lg:col-span-4">
                    <div className="flex items-center justify-between px-1">
                      <span className="font-mono text-[11px] font-medium uppercase tracking-wider text-muted-foreground">
                        1 · Opening Hook (Swapped)
                      </span>
                      <SlidersHorizontal className="h-3.5 w-3.5 text-signal" />
                    </div>
                    {HOOK_VARIATIONS.map((hook, idx) => (
                      <div
                        key={hook.id}
                        className={`rounded-xl border p-3.5 text-left transition-colors ${
                          idx === 0
                            ? "border-signal/40 bg-signal-soft/70"
                            : "border-border bg-background"
                        }`}
                      >
                        <div className="flex items-center justify-between font-mono text-[10px] text-muted-foreground">
                          <span className={idx === 0 ? "font-semibold text-signal" : ""}>
                            {hook.id} · {hook.angle}
                          </span>
                          <span>{hook.time}</span>
                        </div>
                        <p className="mt-1.5 text-sm font-medium leading-snug text-foreground">
                          {hook.copy}
                        </p>
                      </div>
                    ))}
                  </div>

                  {/* Column 2: Locked Authentic Demo */}
                  <div className="flex flex-col lg:col-span-5">
                    <div className="mb-2.5 flex items-center justify-between px-1">
                      <span className="font-mono text-[11px] font-medium uppercase tracking-wider text-muted-foreground">
                        2 · Source Product Demo (Locked)
                      </span>
                      <Lock className="h-3.5 w-3.5 text-foreground" />
                    </div>
                    <div className="viewfinder-corners flex flex-1 flex-col justify-between rounded-2xl border border-primary/20 bg-primary p-6 text-primary-foreground">
                      <div className="flex items-center justify-between font-mono text-[11px] text-primary-foreground/70">
                        <span>IMMUTABLE TRACK</span>
                        <span>SHA-256 VERIFIED</span>
                      </div>
                      <div className="my-8 text-center">
                        <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-full border border-white/20 bg-white/10">
                          <Film className="h-5 w-5 text-white" />
                        </div>
                        <p className="font-display text-xl font-semibold tracking-tight text-white">
                          Original demonstration preserved frame-for-frame
                        </p>
                        <p className="mx-auto mt-2 max-w-xs text-sm text-primary-foreground/75">
                          No synthetic product transformations, invented functions, or fake claims.
                        </p>
                      </div>
                      <div className="rounded-xl border border-white/15 bg-white/10 px-4 py-2.5 text-center text-xs font-medium text-white">
                        + Synchronized, safe-area-aware captions overlaid
                      </div>
                    </div>
                  </div>

                  {/* Column 3: CTA Overlay */}
                  <div className="flex flex-col lg:col-span-3">
                    <div className="mb-2.5 flex items-center justify-between px-1">
                      <span className="font-mono text-[11px] font-medium uppercase tracking-wider text-muted-foreground">
                        3 · CTA Card (Swapped)
                      </span>
                      <Layers className="h-3.5 w-3.5 text-signal" />
                    </div>
                    <div className="flex flex-1 flex-col justify-between gap-3 rounded-2xl border border-border bg-secondary/40 p-4">
                      <div className="space-y-2.5">
                        <div className="rounded-xl border border-border bg-card p-3">
                          <div className="font-mono text-[10px] text-muted-foreground">CTA A</div>
                          <p className="mt-1 text-sm font-medium text-foreground">
                            See the collection
                          </p>
                        </div>
                        <div className="rounded-xl border border-border bg-card p-3">
                          <div className="font-mono text-[10px] text-muted-foreground">CTA B</div>
                          <p className="mt-1 text-sm font-medium text-foreground">
                            Explore sizes &amp; finishes
                          </p>
                        </div>
                        <div className="rounded-xl border border-border bg-card p-3">
                          <div className="font-mono text-[10px] text-muted-foreground">CTA C</div>
                          <p className="mt-1 text-sm font-medium text-foreground">
                            Shop everyday essentials
                          </p>
                        </div>
                      </div>
                      <div className="rounded-xl bg-primary px-3.5 py-2.5 text-center font-mono text-[11px] text-primary-foreground">
                        Export MP4 · Approval required
                      </div>
                    </div>
                  </div>
                </div>
                <p className="mt-4 text-center font-mono text-[11px] text-muted-foreground">
                  Powered by our four-layer Remotion + FFmpeg rendering pipeline with
                  SHA-256 source verification and approval gating.
                </p>
              </div>
            </div>
          </div>
        </section>

        {/* How it works */}
        <section id="how-it-works" className="py-24">
          <div className="container">
            <div className="mx-auto max-w-2xl text-center">
              <p className="font-mono text-xs font-medium uppercase tracking-widest text-signal">
                Workflow
              </p>
              <h2 className="mt-3 font-display text-3xl font-semibold tracking-tight text-foreground sm:text-4xl">
                Built around repeatability, not guesswork
              </h2>
              <p className="mt-4 text-base leading-relaxed text-muted-foreground sm:text-lg">
                Turn one strong shoot into a disciplined monthly creative testing cadence without
                compromising brand accuracy.
              </p>
            </div>

            <div className="mt-14 grid gap-6 md:grid-cols-3">
              {WORKFLOW_STEPS.map((step) => {
                const Icon = step.icon;
                return (
                  <Card key={step.number} className="relative overflow-hidden">
                    <CardHeader className="pb-4">
                      <div className="mb-4 flex items-center justify-between">
                        <span className="flex h-11 w-11 items-center justify-center rounded-xl border border-border bg-secondary text-foreground">
                          <Icon className="h-5 w-5" />
                        </span>
                        <span className="font-mono text-xs font-medium text-muted-foreground">
                          {step.number}
                        </span>
                      </div>
                      <CardTitle className="text-xl">{step.title}</CardTitle>
                    </CardHeader>
                    <CardContent>
                      <CardDescription className="text-[15px]">{step.description}</CardDescription>
                    </CardContent>
                  </Card>
                );
              })}
            </div>
          </div>
        </section>

        {/* Authenticity guardrail section */}
        <section id="authenticity" className="border-y border-border/80 bg-card py-20">
          <div className="container">
            <div className="grid items-center gap-12 lg:grid-cols-2">
              <div>
                <Badge variant="outline" className="mb-4 font-mono text-[11px]">
                  <ShieldCheck className="h-3.5 w-3.5 text-signal" />
                  Core Principle
                </Badge>
                <h2 className="font-display text-3xl font-semibold tracking-tight text-foreground sm:text-4xl">
                  Your product already proves itself. We never fabricate what isn’t there.
                </h2>
                <p className="mt-4 text-base leading-relaxed text-muted-foreground sm:text-lg">
                  Homeware and e-commerce shoppers spot misleading AI ads immediately. FrameTest AI
                  is architected so every creative brief pairs your original video demo with an
                  explicit list of verified facts and prohibited claims before a single frame is
                  exported.
                </p>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                {[
                  {
                    title: "Original footage locked",
                    body: "Source demonstration clips are stored immutably with SHA-256 verification.",
                  },
                  {
                    title: "Verified facts only",
                    body: "AI prompts are constrained strictly to brand-approved product details.",
                  },
                  {
                    title: "Human sign-off gate",
                    body: "Nothing leaves the approval queue without explicit brand review.",
                  },
                  {
                    title: "Multi-tenant isolation",
                    body: "Workspace boundaries keep brands, briefs, and assets cleanly separated.",
                  },
                ].map((item) => (
                  <div
                    key={item.title}
                    className="rounded-2xl border border-border bg-background p-5"
                  >
                    <Check className="h-4 w-4 text-signal" />
                    <h3 className="mt-3 font-display text-base font-semibold text-foreground">
                      {item.title}
                    </h3>
                    <p className="mt-1.5 text-sm leading-relaxed text-muted-foreground">
                      {item.body}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>

        {/* Commercial offer */}
        <section id="pricing" className="py-24">
          <div className="container">
            <div className="mx-auto max-w-2xl text-center">
              <p className="font-mono text-xs font-medium uppercase tracking-widest text-signal">
                Commercial Offer
              </p>
              <h2 className="mt-3 font-display text-3xl font-semibold tracking-tight text-foreground sm:text-4xl">
                Focused for one brand today. Ready for agencies tomorrow.
              </h2>
              <p className="mt-4 text-base text-muted-foreground">
                Starter and Agency entitlements are enforced by the backend and synchronized via
                Stripe webhooks once live Price IDs are configured.
              </p>
            </div>

            <div className="mx-auto mt-14 grid max-w-4xl gap-6 md:grid-cols-2">
              {/* Starter */}
              <Card className="flex flex-col border-primary/30 shadow-elevated">
                <CardHeader>
                  <div className="mb-2 flex items-center justify-between">
                    <Badge variant="accent">Initial Offer</Badge>
                    <span className="font-mono text-xs text-muted-foreground">starter</span>
                  </div>
                  <CardTitle className="text-2xl">Brand Starter</CardTitle>
                  <CardDescription className="text-[15px]">
                    Designed for a single e-commerce or homeware brand running structured creative
                    tests each month.
                  </CardDescription>
                </CardHeader>
                <CardContent className="flex flex-1 flex-col">
                  <ul className="space-y-3 text-sm text-foreground">
                    {[
                      "1 brand per subscription",
                      "12 captioned video exports per month",
                      "3 product creative briefs per month",
                      "Multiple opening hook, caption & CTA variations per demo",
                      "1 dedicated brand approval queue",
                    ].map((line) => (
                      <li key={line} className="flex items-start gap-2.5">
                        <Check className="mt-0.5 h-4 w-4 shrink-0 text-signal" />
                        <span>{line}</span>
                      </li>
                    ))}
                  </ul>
                  <div className="mt-8">
                    <Button variant="accent" className="w-full" asChild>
                      <Link href="/register">Create workspace</Link>
                    </Button>
                  </div>
                </CardContent>
              </Card>

              {/* Agency */}
              <Card className="flex flex-col bg-secondary/35">
                <CardHeader>
                  <div className="mb-2 flex items-center justify-between">
                    <Badge variant="outline">Future Plan</Badge>
                    <span className="font-mono text-xs text-muted-foreground">agency</span>
                  </div>
                  <CardTitle className="text-2xl">Agency</CardTitle>
                  <CardDescription className="text-[15px]">
                    Architected into the data model from day one to support teams managing multiple
                    client review streams.
                  </CardDescription>
                </CardHeader>
                <CardContent className="flex flex-1 flex-col">
                  <ul className="space-y-3 text-sm text-muted-foreground">
                    {[
                      "5 separate approval queues",
                      "Isolated review permissions per client stream",
                      "Multi-brand creative library foundation",
                      "Higher monthly brief and export entitlements (TBD)",
                    ].map((line) => (
                      <li key={line} className="flex items-start gap-2.5">
                        <Check className="mt-0.5 h-4 w-4 shrink-0 text-muted-foreground" />
                        <span>{line}</span>
                      </li>
                    ))}
                  </ul>
                  <div className="mt-8">
                    <Button variant="outline" className="w-full" disabled>
                      Planned for future release
                    </Button>
                  </div>
                </CardContent>
              </Card>
            </div>
          </div>
        </section>
      </main>

      {/* Footer */}
      <footer className="border-t border-border bg-card">
        <div className="container py-10">
          <div className="flex flex-col items-start justify-between gap-6 sm:flex-row sm:items-center">
            <LogoMark />
            <div className="flex flex-wrap items-center gap-6 text-sm text-muted-foreground">
              <Link href="/dashboard" className="hover:text-foreground">
                Dashboard
              </Link>
              <Link href="/login" className="hover:text-foreground">
                Log in
              </Link>
              <Link href="/register" className="hover:text-foreground">
                Register
              </Link>
              <span className="font-mono text-xs">Authenticity-first ad testing</span>
            </div>
          </div>
          <Separator className="my-6" />
          <p className="text-xs text-muted-foreground">
            FrameTest AI — Keep your original product demonstration footage untouched while testing
            grounded opening hooks, synchronized captions, and CTAs.
          </p>
        </div>
      </footer>
    </div>
  );
}
