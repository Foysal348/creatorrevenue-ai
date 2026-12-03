"use client";

import { useEffect, useRef } from "react";

interface NodeParticle {
  x: number;
  y: number;
  vx: number;
  vy: number;
  r: number;
  color: string;
  rgb: string;
  phase: number;
}

interface EdgePulse {
  fromIdx: number;
  toIdx: number;
  t: number;
  speed: number;
  color: string;
}

const NODE_PALETTE = [
  { color: "#009E73", rgb: "0, 158, 115" },
  { color: "#0072B2", rgb: "0, 114, 178" },
  { color: "#6366F1", rgb: "99, 102, 241" },
];

export function AmbientBackgroundCanvas() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let width = window.innerWidth;
    let height = window.innerHeight;
    let dpr = Math.min(window.devicePixelRatio || 1, 2);

    const nodes: NodeParticle[] = [];
    const pulses: EdgePulse[] = [];
    const pointer = { x: -9999, y: -9999, active: false };

    const initNodes = () => {
      nodes.length = 0;
      pulses.length = 0;
      const targetCount = width < 640 ? 38 : width < 1024 ? 65 : 95;
      for (let i = 0; i < targetCount; i++) {
        const swatch = NODE_PALETTE[i % NODE_PALETTE.length];
        const angle = (i * 2.39996) % (Math.PI * 2);
        const speed = 0.22 + (i % 5) * 0.07;
        nodes.push({
          x: Math.random() * width,
          y: Math.random() * height,
          vx: Math.cos(angle) * speed,
          vy: Math.sin(angle) * speed,
          r: 3.4 + (i % 3) * 1.1,
          color: swatch.color,
          rgb: swatch.rgb,
          phase: Math.random() * Math.PI * 2,
        });
      }
    };

    const resize = () => {
      width = window.innerWidth;
      height = window.innerHeight;
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      canvas.style.width = `${width}px`;
      canvas.style.height = `${height}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      initNodes();
    };

    const onMouseMove = (ev: MouseEvent) => {
      pointer.x = ev.clientX;
      pointer.y = ev.clientY;
      pointer.active = true;
    };

    const onMouseLeave = () => {
      pointer.active = false;
    };

    resize();
    window.addEventListener("resize", resize, { passive: true });
    window.addEventListener("mousemove", onMouseMove, { passive: true });
    window.addEventListener("mouseleave", onMouseLeave, { passive: true });

    let rafId = 0;
    let time = 0;
    let frameCount = 0;

    const drawFrame = (animate: boolean) => {
      ctx.clearRect(0, 0, width, height);

      // 1. Soft breathing aurora atmospheric washes
      const orb1X = width * (0.18 + Math.sin(time * 0.18) * 0.08);
      const orb1Y = height * (0.2 + Math.cos(time * 0.15) * 0.07);
      const orb2X = width * (0.82 + Math.cos(time * 0.14) * 0.08);
      const orb2Y = height * (0.28 + Math.sin(time * 0.19) * 0.09);
      const orb3X = width * (0.5 + Math.sin(time * 0.12 + 1.4) * 0.12);
      const orb3Y = height * (0.82 + Math.cos(time * 0.16) * 0.08);

      const orbs = [
        { x: orb1X, y: orb1Y, r: Math.max(width, height) * 0.34, color: "rgba(0, 158, 115, 0.085)" },
        { x: orb2X, y: orb2Y, r: Math.max(width, height) * 0.36, color: "rgba(0, 114, 178, 0.085)" },
        { x: orb3X, y: orb3Y, r: Math.max(width, height) * 0.32, color: "rgba(99, 102, 241, 0.07)" },
      ];

      for (const orb of orbs) {
        const grad = ctx.createRadialGradient(orb.x, orb.y, 0, orb.x, orb.y, orb.r);
        grad.addColorStop(0, orb.color);
        grad.addColorStop(1, "rgba(248, 250, 252, 0)");
        ctx.fillStyle = grad;
        ctx.fillRect(0, 0, width, height);
      }

      // 2. Update particle positions with gentle cursor interaction
      const linkDist = width < 640 ? 155 : 220;
      const pointerDist = 240;

      if (animate) {
        for (const n of nodes) {
          if (pointer.active) {
            const dx = n.x - pointer.x;
            const dy = n.y - pointer.y;
            const distSq = dx * dx + dy * dy;
            if (distSq > 4 && distSq < pointerDist * pointerDist) {
              const dist = Math.sqrt(distSq);
              const force = (1 - dist / pointerDist) * 0.045;
              n.vx += (dx / dist) * force;
              n.vy += (dy / dist) * force;
            }
          }

          // Gentle velocity damping back toward cruise speed
          const speed = Math.hypot(n.vx, n.vy);
          if (speed > 0.85) {
            n.vx *= 0.96;
            n.vy *= 0.96;
          } else if (speed < 0.14) {
            n.vx *= 1.02;
            n.vy *= 1.02;
          }

          n.x += n.vx;
          n.y += n.vy;

          // Wrap smoothly across viewport boundaries
          if (n.x < -20) n.x = width + 20;
          if (n.x > width + 20) n.x = -20;
          if (n.y < -20) n.y = height + 20;
          if (n.y > height + 20) n.y = -20;
        }
      }

      // 3. Draw constellation links & spawn occasional traveling signal pulses
      const candidateEdges: Array<[number, number]> = [];
      for (let i = 0; i < nodes.length; i++) {
        const a = nodes[i];
        for (let j = i + 1; j < nodes.length; j++) {
          const b = nodes[j];
          const dx = a.x - b.x;
          const dy = a.y - b.y;
          const distSq = dx * dx + dy * dy;
          if (distSq < linkDist * linkDist) {
            const dist = Math.sqrt(distSq);
            const alpha = (1 - dist / linkDist) * 0.28;
            ctx.beginPath();
            ctx.moveTo(a.x, a.y);
            ctx.lineTo(b.x, b.y);
            ctx.strokeStyle = `rgba(${a.rgb}, ${alpha.toFixed(3)})`;
            ctx.lineWidth = 3;
            ctx.stroke();

            if (animate && candidateEdges.length < 28 && dist > 55) {
              candidateEdges.push([i, j]);
            }
          }
        }

        // Tactile pointer filaments
        if (pointer.active) {
          const pdx = a.x - pointer.x;
          const pdy = a.y - pointer.y;
          const pDistSq = pdx * pdx + pdy * pdy;
          if (pDistSq < pointerDist * pointerDist) {
            const pDist = Math.sqrt(pDistSq);
            const pAlpha = (1 - pDist / pointerDist) * 0.36;
            ctx.beginPath();
            ctx.moveTo(a.x, a.y);
            ctx.lineTo(pointer.x, pointer.y);
            ctx.strokeStyle = `rgba(${a.rgb}, ${pAlpha.toFixed(3)})`;
            ctx.lineWidth = 3.3;
            ctx.stroke();
          }
        }
      }

      // Spawn glowing micro-packets along connected edges
      if (animate && frameCount % 24 === 0 && pulses.length < 14 && candidateEdges.length > 0) {
        const [fromIdx, toIdx] =
          candidateEdges[Math.floor(Math.random() * candidateEdges.length)];
        pulses.push({
          fromIdx,
          toIdx,
          t: 0,
          speed: 0.015 + Math.random() * 0.012,
          color: nodes[fromIdx].color,
        });
      }

      // Draw & advance edge pulses
      for (let p = pulses.length - 1; p >= 0; p--) {
        const pulse = pulses[p];
        const a = nodes[pulse.fromIdx];
        const b = nodes[pulse.toIdx];
        if (!a || !b) {
          pulses.splice(p, 1);
          continue;
        }
        const px = a.x + (b.x - a.x) * pulse.t;
        const py = a.y + (b.y - a.y) * pulse.t;

        ctx.beginPath();
        ctx.arc(px, py, 3.0, 0, Math.PI * 2);
        ctx.fillStyle = pulse.color;
        ctx.globalAlpha = Math.sin(pulse.t * Math.PI) * 0.85;
        ctx.fill();
        ctx.globalAlpha = 1;

        if (animate) {
          pulse.t += pulse.speed;
          if (pulse.t >= 1) {
            pulses.splice(p, 1);
          }
        }
      }

      // 4. Draw luminous constellation nodes
      for (const n of nodes) {
        const breathe = 0.55 + 0.35 * Math.sin(time * 1.4 + n.phase);
        // Subtle outer halo
        ctx.beginPath();
        ctx.arc(n.x, n.y, n.r * 1.9, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(${n.rgb}, ${(breathe * 0.16).toFixed(3)})`;
        ctx.fill();

        // Crisp core dot
        ctx.beginPath();
        ctx.arc(n.x, n.y, n.r, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(${n.rgb}, ${(0.42 + breathe * 0.36).toFixed(3)})`;
        ctx.fill();
      }
    };

    const tick = () => {
      if (!document.hidden) {
        time += 0.016;
        frameCount += 1;
        drawFrame(true);
      }
      rafId = window.requestAnimationFrame(tick);
    };

    if (reducedMotion) {
      drawFrame(false);
    } else {
      rafId = window.requestAnimationFrame(tick);
    }

    return () => {
      window.cancelAnimationFrame(rafId);
      window.removeEventListener("resize", resize);
      window.removeEventListener("mousemove", onMouseMove);
      window.removeEventListener("mouseleave", onMouseLeave);
    };
  }, []);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-0 h-full w-full"
    />
  );
}
