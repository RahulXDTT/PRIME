"use client";

import { useEffect, useRef, useCallback } from "react";

interface Pixel {
  x: number;
  y: number;
  baseAlpha: number;
  phase: number;
  speed: number;
  r: number;
  g: number;
  b: number;
}

export default function PixelWaveBackground() {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const animFrameRef = useRef<number>(0);
  const pixelsRef = useRef<Pixel[]>([]);
  const mouseRef = useRef({ x: -1000, y: -1000 });
  const timeRef = useRef(0);

  const initPixels = useCallback((canvas: HTMLCanvasElement) => {
    const pixels: Pixel[] = [];
    const pixelSize = 4;
    const gap = 6;
    const step = pixelSize + gap;
    const cols = Math.ceil(canvas.width / step);
    const rows = Math.ceil(canvas.height / step);

    // Color palette: purple → pink → blue gradient
    const colors = [
      { r: 155, g: 92, b: 255 },   // purple
      { r: 180, g: 70, b: 255 },   // light purple
      { r: 200, g: 60, b: 240 },   // purple-pink
      { r: 255, g: 79, b: 216 },   // pink
      { r: 92, g: 138, b: 255 },   // blue
      { r: 79, g: 255, b: 224 },   // cyan
    ];

    for (let row = 0; row < rows; row++) {
      for (let col = 0; col < cols; col++) {
        const x = col * step;
        const y = row * step;

        // Create wave pattern - multiple overlapping sine waves
        const normalizedX = x / canvas.width;
        const normalizedY = y / canvas.height;

        // Multiple wave functions for complex pattern
        const wave1 = Math.sin(normalizedX * 8 + normalizedY * 3) * 0.5 + 0.5;
        const wave2 = Math.sin(normalizedX * 4 - normalizedY * 6) * 0.5 + 0.5;
        const wave3 = Math.sin((normalizedX + normalizedY) * 5) * 0.5 + 0.5;
        const wave4 = Math.sin(normalizedX * 12 + normalizedY * 2) * 0.3 + 0.5;

        const combinedWave = (wave1 * 0.35 + wave2 * 0.25 + wave3 * 0.25 + wave4 * 0.15);

        // Only show pixels where wave value is significant (creates wave bands)
        const threshold = 0.35;
        const waveIntensity = Math.max(0, (combinedWave - threshold) / (1 - threshold));

        if (waveIntensity > 0) {
          // Pick color based on position
          const colorIndex = Math.floor(((normalizedX * 2 + normalizedY + combinedWave) % 1) * colors.length);
          const color = colors[Math.abs(colorIndex) % colors.length];

          pixels.push({
            x,
            y,
            baseAlpha: waveIntensity * 0.6,
            phase: normalizedX * 4 + normalizedY * 2 + Math.random() * 0.5,
            speed: 0.3 + Math.random() * 0.4,
            r: color.r + Math.floor(Math.random() * 20 - 10),
            g: color.g + Math.floor(Math.random() * 20 - 10),
            b: color.b + Math.floor(Math.random() * 20 - 10),
          });
        }
      }
    }

    return pixels;
  }, []);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext("2d", { alpha: true });
    if (!ctx) return;

    const resize = () => {
      const dpr = window.devicePixelRatio || 1;
      canvas.width = window.innerWidth * dpr;
      canvas.height = window.innerHeight * dpr;
      canvas.style.width = `${window.innerWidth}px`;
      canvas.style.height = `${window.innerHeight}px`;
      ctx.scale(dpr, dpr);
      pixelsRef.current = initPixels(canvas);
    };

    const handleMouseMove = (e: MouseEvent) => {
      mouseRef.current = { x: e.clientX, y: e.clientY };
    };

    resize();
    window.addEventListener("resize", resize);
    window.addEventListener("mousemove", handleMouseMove);

    const pixelSize = 4;

    const animate = () => {
      timeRef.current += 0.008;
      const t = timeRef.current;

      ctx.clearRect(0, 0, canvas.width, canvas.height);

      const mx = mouseRef.current.x;
      const my = mouseRef.current.y;

      for (const pixel of pixelsRef.current) {
        // Animated wave modulation
        const waveAnim = Math.sin(pixel.phase + t * pixel.speed) * 0.5 + 0.5;
        const wave2Anim = Math.sin(pixel.phase * 1.5 + t * 0.5) * 0.3 + 0.5;

        let alpha = pixel.baseAlpha * (0.3 + waveAnim * 0.5 + wave2Anim * 0.2);

        // Mouse interaction: pixels glow when cursor is near
        const dx = pixel.x - mx;
        const dy = pixel.y - my;
        const dist = Math.sqrt(dx * dx + dy * dy);
        const mouseRadius = 200;

        if (dist < mouseRadius) {
          const proximity = 1 - dist / mouseRadius;
          alpha = Math.min(1, alpha + proximity * 0.8);
        }

        if (alpha < 0.02) continue;

        ctx.fillStyle = `rgba(${pixel.r}, ${pixel.g}, ${pixel.b}, ${alpha})`;
        ctx.fillRect(
          pixel.x / (window.devicePixelRatio || 1),
          pixel.y / (window.devicePixelRatio || 1),
          pixelSize / (window.devicePixelRatio || 1),
          pixelSize / (window.devicePixelRatio || 1)
        );
      }

      animFrameRef.current = requestAnimationFrame(animate);
    };

    animate();

    return () => {
      cancelAnimationFrame(animFrameRef.current);
      window.removeEventListener("resize", resize);
      window.removeEventListener("mousemove", handleMouseMove);
    };
  }, [initPixels]);

  return (
    <canvas
      ref={canvasRef}
      className="fixed inset-0 z-0 pointer-events-none"
      style={{ opacity: 0.7 }}
    />
  );
}
