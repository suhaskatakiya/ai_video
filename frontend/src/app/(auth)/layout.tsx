import type { ReactNode } from "react";
import Link from "next/link";
import { ShieldCheck } from "lucide-react";

import { LogoMark } from "@/components/brand/LogoMark";

export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="grid min-h-screen bg-background lg:grid-cols-12">
      {/* Left studio panel */}
      <div className="hidden flex-col justify-between bg-primary p-10 text-primary-foreground lg:col-span-5 lg:flex">
        <Link href="/" className="inline-flex w-fit focus-visible:outline-none">
          <span className="rounded-xl bg-white/10 px-3 py-2">
            <LogoMark className="text-white" />
          </span>
        </Link>

        <div className="space-y-6">
          <p className="font-mono text-xs uppercase tracking-widest text-primary-foreground/60">
            FrameTest AI Studio
          </p>
          <h2 className="font-display text-3xl font-semibold leading-tight tracking-tight text-white">
            One authentic product demo. Disciplined creative testing at scale.
          </h2>
          <p className="max-w-md text-sm leading-relaxed text-primary-foreground/75">
            Vary your opening hooks, captions, and calls-to-action across every key social format
            while keeping your product demonstration completely untouched.
          </p>
        </div>

        <div className="flex items-center gap-2.5 text-xs text-primary-foreground/70">
          <ShieldCheck className="h-4 w-4 text-signal" />
          Multi-tenant architecture · No credentials stored in client code
        </div>
      </div>

      {/* Right form panel */}
      <div className="flex flex-col justify-center px-6 py-12 sm:px-12 lg:col-span-7">
        <div className="mx-auto w-full max-w-md">
          <div className="mb-8 lg:hidden">
            <Link href="/">
              <LogoMark />
            </Link>
          </div>
          {children}
        </div>
      </div>
    </div>
  );
}
