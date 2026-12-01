import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "CreatorRevenue AI — Autonomous Zyrelyx Revenue Optimization",
  description:
    "Closed-loop multi-agent revenue optimization cockpit for Zyrelyx creator storefronts, Superlinks, and 90/10 protected payouts.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen antialiased bg-slate-950 text-slate-100">
        {children}
      </body>
    </html>
  );
}
