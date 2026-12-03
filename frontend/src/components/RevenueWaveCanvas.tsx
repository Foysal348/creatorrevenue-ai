"use client";

import { useEffect, useRef } from "react";

interface RevenueWaveCanvasProps {
  variant?: "hero" | "benchmark";
  className?: string;
}

/**
 * 60fps zero-dependency 3D-projected flowing silk ribbon wave (Stripe-inspired).
 * Responds smoothly to mouse movement, scales to devicePixelRatio, pauses when tab is hidden,
 * and respects prefers-reduced-motion.
 */
export function RevenueWaveCanvas({
  variant = "hero",
  className = "",
}: RevenueWaveCanvasProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const pointerRef = useRef({ x: 0.5, y: 0.5, targetX: 0.5, targetY: 0.5 });

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const reducedMotion =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    let rafId = 0;
    let width = 0;
    let height = 0;
    let dpr = 1;

    const resize = () => {
      const rect = canvas.getBoundingClientRect();
      width = Math.max(1, Math.floor(rect.width));
      height = Math.max(1, Math.floor(rect.height));
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(canvas);

    const onPointerMove = (ev: PointerEvent) => {
      const rect = canvas.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) return;
      pointerRef.current.targetX = Math.max(0, Math.min(1, (ev.clientX - rect.left) / rect.width));
      pointerRef.current.targetY = Math.max(0, Math.min(1, (ev.clientY - rect.top) / rect.height));
    };

    window.addEventListener("pointermove", onPointerMove, { passive: true });

    const strandCount = 30;
    const steps = 64;

    const drawFrame = (t: number) => {
      const p = pointerRef.current;
      p.x += (p.targetX - p.x) * 0.05;
      p.y += (p.targetY - p.y) * 0.05;

      ctx.clearRect(0, 0, width, height);

      // Subtle ambient aurora bloom behind the ribbon
      const bloomX = width * (0.28 + p.x * 0.44);
      const bloomY = height * (0.35 + p.y * 0.3);
      const bloom = ctx.createRadialGradient(bloomX, bloomY, 10, bloomX, bloomY, width * 0.55);
      if (variant === "benchmark") {
        bloom.addColorStop(0, "rgba(192, 132, 252, 0.24)");
        bloom.addColorStop(0.45, "rgba(99, 102, 241, 0.12)");
        bloom.addColorStop(1, "rgba(10, 22, 40, 0)");
      } else {
        bloom.addColorStop(0, "rgba(16, 185, 129, 0.20)");
        bloom.addColorStop(0.45, "rgba(56, 189, 248, 0.12)");
        bloom.addColorStop(1, "rgba(10, 22, 40, 0)");
      }
      ctx.fillStyle = bloom;
      ctx.fillRect(0, 0, width, height);

      const tiltY = (p.y - 0.5) * 28;
      const phaseShift = (p.x - 0.5) * 1.4;

      for (let s = 0; s < strandCount; s++) {
        const depth = s / (strandCount - 1); // 0 = back, 1 = front
        const yBase = height * (0.56 + (depth - 0.5) * 0.22) + tiltY * (depth - 0.5);

        const grad = ctx.createLinearGradient(0, 0, width, 0);
        const alpha = 0.14 + depth * 0.62;
        if (variant === "benchmark") {
          grad.addColorStop(0.0, `rgba(251, 146, 60, ${(alpha * 0.55).toFixed(3)})`);
          grad.addColorStop(0.32, `rgba(244, 114, 182, ${alpha.toFixed(3)})`);
          grad.addColorStop(0.62, `rgba(168, 85, 247, ${alpha.toFixed(3)})`);
          grad.addColorStop(1.0, `rgba(99, 102, 241, ${(alpha * 0.45).toFixed(3)})`);
        } else {
          grad.addColorStop(0.0, `rgba(16, 185, 129, ${(alpha * 0.45).toFixed(3)})`);
          grad.addColorStop(0.35, `rgba(45, 212, 191, ${alpha.toFixed(3)})`);
          grad.addColorStop(0.68, `rgba(56, 189, 248, ${alpha.toFixed(3)})`);
          grad.addColorStop(1.0, `rgba(129, 140, 248, ${(alpha * 0.5).toFixed(3)})`);
        }

        ctx.beginPath();
        for (let i = 0; i <= steps; i++) {
          const u = i / steps;
          const x = u * width;
          // 3D twisted ribbon envelope
          const twist = Math.sin(u * Math.PI * 2.1 - t * 0.9 + depth * 2.2 + phaseShift);
          const lift = Math.cos(u * Math.PI * 1.35 + t * 0.55 - depth * 1.4);
          const arch = Math.sin(u * Math.PI) * (height * 0.34);
          const y =
            yBase -
            arch * (0.28 + depth * 0.35) * (u - 0.35) +
            twist * (14 + depth * 24) +
            lift * (10 + (1 - depth) * 14);
          if (i === 0) {
            ctx.moveTo(x, y);
          } else {
            ctx.lineTo(x, y);
          }
        }
        ctx.strokeStyle = grad;
        ctx.lineWidth = 0.75 + depth * 0.95;
        ctx.stroke();
      }
    };

    if (reducedMotion) {
      drawFrame(1.4);
    } else {
      let start = performance.now();
      const loop = (now: number) => {
        if (!document.hidden) {
          const elapsed = (now - start) / 1000;
          drawFrame(elapsed);
        } else {
          start = now;
        }
        rafId = window.requestAnimationFrame(loop);
      };
      rafId = window.requestAnimationFrame(loop);
    }

    return () => {
      window.cancelAnimationFrame(rafId);
      window.removeEventListener("pointermove", onPointerMove);
      ro.disconnect();
    };
  }, [variant]);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      className={`pointer-events-none block h-full w-full ${className}`}
    />
  );
}
