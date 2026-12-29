import type { Metadata } from "next";
import "@fontsource-variable/inter";
import "@fontsource-variable/plus-jakarta-sans";
import "@fontsource-variable/jetbrains-mono";

import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "FrameTest AI — Authentic Video Ad Variation Studio",
    template: "%s · FrameTest AI",
  },
  description:
    "Generate, review, approve, and test multiple video ad variations from your existing product demonstration footage without inventing unsupported claims.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-background text-foreground antialiased">{children}</body>
    </html>
  );
}
