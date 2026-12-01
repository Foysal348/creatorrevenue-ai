import * as React from "react";
import { cn } from "@/lib/utils";

export function Alert({
  className,
  variant = "info",
  ...props
}: React.HTMLAttributes<HTMLDivElement> & { variant?: "info" | "warning" | "error" }) {
  const styles = {
    info: "border-sky-200 bg-sky-50 text-sky-950",
    warning: "border-amber-300 bg-amber-50 text-amber-950",
    error: "border-rose-300 bg-rose-50 text-rose-950",
  }[variant];

  return (
    <div
      role="alert"
      className={cn("rounded-xl border px-4 py-3 text-xs leading-relaxed", styles, className)}
      {...props}
    />
  );
}
