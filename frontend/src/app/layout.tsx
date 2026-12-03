import type { Metadata } from "next";
import "./globals.css";
import { AmbientBackgroundCanvas } from "@/components/AmbientBackgroundCanvas";
import { DemoProvider } from "@/components/DemoProvider";
import { AppShell } from "@/components/AppShell";

export const metadata: Metadata = {
  title: "CreatorRevenue AI — Autonomous Zyrelyx Revenue Optimization",
  description:
    "Closed-loop multi-agent revenue optimization cockpit for LearnLab and Zyrelyx creator storefronts.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="relative min-h-screen antialiased bg-slate-50 text-slate-900">
        <AmbientBackgroundCanvas />
        <div className="relative z-10">
          <DemoProvider>
            <AppShell>{children}</AppShell>
          </DemoProvider>
        </div>
      </body>
    </html>
  );
}
