"use client";

import React, { useRef, useState } from "react";
import { cn } from "@/lib/utils";

type AccentBar = "emerald" | "blue" | "indigo" | "amber" | "none";

interface SpotlightCardProps extends React.HTMLAttributes<HTMLDivElement> {
  spotlightColor?: string;
  tilt?: boolean;
  accentBar?: AccentBar;
}

const ACCENT_GRADIENTS: Record<Exclude<AccentBar, "none">, string> = {
  emerald: "from-emerald-400 via-teal-400 to-sky-400",
  blue: "from-sky-400 via-[#0072B2] to-indigo-400",
  indigo: "from-indigo-400 via-violet-400 to-sky-400",
  amber: "from-amber-400 via-orange-400 to-rose-400",
};

/**
 * Raycast/Stripe-inspired cursor-tracking spotlight card with deep vivid hover glow,
 * subtle luminous top accent bar, and optional 3D perspective tilt.
 */
export function SpotlightCard({
  className,
  children,
  spotlightColor = "rgba(0, 158, 115, 0.28)",
  tilt = false,
  accentBar = "none",
  ...props
}: SpotlightCardProps) {
  const ref = useRef<HTMLDivElement | null>(null);
  const [coords, setCoords] = useState({ x: 50, y: 50, active: false, rx: 0, ry: 0 });

  const handleMove = (ev: React.MouseEvent<HTMLDivElement>) => {
    const el = ref.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const px = ev.clientX - rect.left;
    const py = ev.clientY - rect.top;
    const nx = rect.width > 0 ? px / rect.width : 0.5;
    const ny = rect.height > 0 ? py / rect.height : 0.5;
    setCoords({
      x: px,
      y: py,
      active: true,
      rx: tilt ? (0.5 - ny) * 6 : 0,
      ry: tilt ? (nx - 0.5) * 7 : 0,
    });
  };

  const handleLeave = () => {
    setCoords((prev) => ({ ...prev, active: false, rx: 0, ry: 0 }));
  };

  return (
    <div
      ref={ref}
      onMouseMove={handleMove}
      onMouseLeave={handleLeave}
      style={{
        transform:
          tilt && coords.active
            ? `perspective(900px) rotateX(${coords.rx.toFixed(2)}deg) rotateY(${coords.ry.toFixed(2)}deg) translateY(-4px)`
            : undefined,
      }}
      className={cn(
        "group relative overflow-hidden rounded-2xl border border-slate-200/85 bg-white/88 backdrop-blur-md text-slate-900 shadow-[0_1px_2px_rgba(15,23,42,0.04),0_8px_24px_-14px_rgba(15,23,42,0.10)] transition-[transform,box-shadow,border-color] duration-250 hover:-translate-y-0.5 hover:border-teal-400/70 hover:shadow-[0_16px_38px_-14px_rgba(0,114,178,0.28),0_0_0_1px_rgba(0,158,115,0.16)]",
        className
      )}
      {...props}
    >
      {accentBar !== "none" && (
        <div
          aria-hidden="true"
          className={cn(
            "pointer-events-none absolute inset-x-0 top-0 h-[3px] bg-gradient-to-r opacity-75 transition-opacity duration-250 group-hover:opacity-100",
            ACCENT_GRADIENTS[accentBar]
          )}
        />
      )}

      {/* Rich dual-layer cursor spotlight */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 transition-opacity duration-250"
        style={{
          opacity: coords.active ? 1 : 0,
          background: `radial-gradient(220px circle at ${coords.x}px ${coords.y}px, ${spotlightColor}, transparent 65%), radial-gradient(440px circle at ${coords.x}px ${coords.y}px, ${spotlightColor}, transparent 75%)`,
        }}
      />

      <div className="relative z-10">{children}</div>
    </div>
  );
}
