"use client";

import { useEffect, useState } from "react";

const PRIME_ASCII = [
  "██████╗ ██████╗ ██╗███╗   ███╗███████╗",
  "██╔══██╗██╔══██╗██║████╗ ████║██╔════╝",
  "██████╔╝██████╔╝██║██╔████╔██║█████╗  ",
  "██╔═══╝ ██╔══██╗██║██║╚██╔╝██║██╔══╝  ",
  "██║     ██║  ██║██║██║ ╚═╝ ██║███████╗",
  "╚═╝     ╚═╝  ╚═╝╚═╝╚═╝     ╚═╝╚══════╝",
];

function hexToRgb(hex: string): [number, number, number] {
  const h = hex.replace("#", "");
  return [
    parseInt(h.substring(0, 2), 16),
    parseInt(h.substring(2, 4), 16),
    parseInt(h.substring(4, 6), 16),
  ];
}

function lerp(a: number, b: number, t: number): number {
  return Math.round(a + (b - a) * t);
}

function getGradientColor(t: number): string {
  const start = hexToRgb("#9b5cff");
  const end = hexToRgb("#ff4fd8");
  return `rgb(${lerp(start[0], end[0], t)}, ${lerp(start[1], end[1], t)}, ${lerp(start[2], end[2], t)})`;
}

export default function PrimeLogo({ className = "" }: { className?: string }) {
  const [visibleLines, setVisibleLines] = useState<number>(0);
  const [glowIntensity, setGlowIntensity] = useState(0);
  const [floatActive, setFloatActive] = useState(false);

  useEffect(() => {
    const revealDone = 150 + PRIME_ASCII.length * 80 + 200;
    const lineTimers = PRIME_ASCII.map((_, i) =>
      setTimeout(() => setVisibleLines(i + 1), 150 + i * 80)
    );
    const glowTimer = setTimeout(() => {
      setGlowIntensity(1);
    }, revealDone);
    const floatTimer = setTimeout(() => {
      setFloatActive(true);
    }, revealDone + 600);
    return () => {
      lineTimers.forEach(clearTimeout);
      clearTimeout(glowTimer);
      clearTimeout(floatTimer);
    };
  }, []);

  const allChars = PRIME_ASCII.join("");
  const totalVisible = allChars.replace(/[\n\s]/g, "").length;
  let globalCharIndex = 0;

  return (
    <div
      className={className}
      style={{
        position: "relative",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        overflow: "visible",
        width: "100%",
        animation: floatActive ? "float 3.5s ease-in-out infinite" : "none",
        transition: "transform 0.6s ease",
      }}
    >
      {/* Glow behind logo */}
      <div
        style={{
          position: "absolute",
          inset: "-32px",
          filter: "blur(48px)",
          opacity: glowIntensity * 0.3,
          background:
            "radial-gradient(ellipse at center, rgba(155, 92, 255, 0.4) 0%, rgba(255, 79, 216, 0.2) 50%, transparent 80%)",
          transition: "opacity 1s ease",
          pointerEvents: "none",
        }}
      />

      <pre
        style={{
          position: "relative",
          fontFamily: "monospace",
          fontSize: "clamp(6px, 2.2vw, 14px)",
          lineHeight: 1.3,
          userSelect: "none",
          textAlign: "center",
          margin: "0 auto",
          whiteSpace: "pre",
          filter: `drop-shadow(0 0 ${8 + glowIntensity * 12}px rgba(155, 92, 255, ${0.3 + glowIntensity * 0.3})) drop-shadow(0 0 ${20 + glowIntensity * 20}px rgba(255, 79, 216, ${0.15 + glowIntensity * 0.15}))`,
          transition: "filter 1s ease",
        }}
      >
        {PRIME_ASCII.map((line, lineIdx) => {
          const lineCharIndex = globalCharIndex;
          return (
            <div
              key={lineIdx}
              style={{
                overflow: "hidden",
                whiteSpace: "pre",
                opacity: lineIdx < visibleLines ? 1 : 0,
                transform: lineIdx < visibleLines ? "translateY(0)" : "translateY(8px)",
                transition: "opacity 0.3s ease, transform 0.3s ease",
              }}
            >
              {line.split("").map((char, charIdx) => {
                const isVisible = char !== " " && char !== "\n";
                if (isVisible) {
                  const t = (lineCharIndex + charIdx) / (totalVisible || 1);
                  globalCharIndex++;
                  return (
                    <span key={charIdx} style={{ color: getGradientColor(Math.min(t, 1)) }}>
                      {char}
                    </span>
                  );
                }
                return (
                  <span key={charIdx} style={{ color: "transparent" }}>
                    {char}
                  </span>
                );
              })}
            </div>
          );
        })}
      </pre>
    </div>
  );
}
