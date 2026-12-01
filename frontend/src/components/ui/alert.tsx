import * as React from "react";
import { cn } from "@/lib/utils";

export function Alert({
  className,
  variant = "info",
  ...props
}: React.HTMLAttributes<HTMLDivElement> & { variant?: "info" | "warning" | "error" }) {
  const styles = {
    info: "border-sky-500/30 bg-sky-500/10 text-sky-100",
    warning: "border-amber-500/40 bg-amber-500/10 text-amber-100",
    error: "border-rose-500/40 bg-rose-500/10 text-rose-100",
  }[variant];

  return (
    <div
      role="alert"
      className={cn("rounded-xl border px-4 py-3 text-xs leading-relaxed", styles, className)}
      {...props}
    />
  );
}
