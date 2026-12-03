"use client";

import React, { useRef, useState } from "react";
import { cn } from "@/lib/utils";

interface SpotlightCardProps extends React.HTMLAttributes<HTMLDivElement> {
  spotlightColor?: string;
  tilt?: boolean;
}

/**
 * Raycast-inspired cursor-tracking spotlight card with optional subtle 3D tilt.
 */
export function SpotlightCard({
  className,
  children,
  spotlightColor = "rgba(16, 185, 129, 0.10)",
  tilt = false,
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
      rx: tilt ? (0.5 - ny) * 5 : 0,
      ry: tilt ? (nx - 0.5) * 6 : 0,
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
            ? `perspective(900px) rotateX(${coords.rx.toFixed(2)}deg) rotateY(${coords.ry.toFixed(2)}deg) translateY(-2px)`
            : undefined,
      }}
      className={cn(
        "relative overflow-hidden rounded-2xl border border-slate-200/85 bg-white/95 text-slate-900 shadow-[0_1px_2px_rgba(15,23,42,0.04),0_8px_24px_-14px_rgba(15,23,42,0.10)] transition-[transform,box-shadow,border-color] duration-200 hover:border-slate-300/90 hover:shadow-[0_10px_28px_-12px_rgba(15,23,42,0.16)]",
        className
      )}
      {...props}
    >
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 transition-opacity duration-300"
        style={{
          opacity: coords.active ? 1 : 0,
          background: `radial-gradient(320px circle at ${coords.x}px ${coords.y}px, ${spotlightColor}, transparent 70%)`,
        }}
      />
      <div className="relative z-10">{children}</div>
    </div>
  );
}
