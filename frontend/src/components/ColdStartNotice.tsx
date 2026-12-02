"use client";

import { Loader2 } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";

export function ColdStartNotice() {
  return (
    <Card className="border-sky-200 bg-sky-50/60">
      <CardContent className="p-6 flex flex-col sm:flex-row items-center justify-center gap-3 text-center sm:text-left">
        <Loader2 className="h-5 w-5 text-[#0072B2] animate-spin shrink-0" />
        <div className="space-y-0.5">
          <p className="text-sm font-semibold text-slate-900">
            Waking up the AI server… (free hosting cold start)
          </p>
          <p className="text-xs text-slate-600">
            Free backend containers &amp; Neon PostgreSQL automatically wake on first request. Thank you for waiting a few seconds.
          </p>
        </div>
      </CardContent>
    </Card>
  );
}
