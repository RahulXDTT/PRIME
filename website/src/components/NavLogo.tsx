"use client";

// Tiny inline ASCII logo for the navbar, using the banner.py gradient (#9b5cff → #ff4fd8)

const PRIME_ASCII_MINI = [
  "██████╗ ██████╗ ██╗███╗   ███╗███████╗",
  "██╔══██╗██╔══██╗██║████╗ ████║██╔════╝",
  "██████╔╝██████╔╝██║██╔████╔██║█████╗  ",
  "██╔═══╝ ██╔══██╗██║██║╚██╔╝██║██╔══╝  ",
  "██║     ██║  ██║██║██║ ╚═╝ ██║███████╗",
  "╚═╝     ╚═╝  ╚═╝╚═╝╚═╝     ╚═╝╚══════╝",
];

function lerp(a: number, b: number, t: number): number {
  return Math.round(a + (b - a) * t);
}

function getGradientColor(t: number): string {
  // #9b5cff → #ff4fd8
  const r = lerp(155, 255, t);
  const g = lerp(92, 79, t);
  const b = lerp(255, 216, t);
  return `rgb(${r}, ${g}, ${b})`;
}

export default function NavLogo() {
  const allChars = PRIME_ASCII_MINI.join("");
  const totalVisible = allChars.replace(/[\s\n]/g, "").length;
  let globalIdx = 0;

  return (
    <a
      href="#"
      style={{
        display: "flex",
        alignItems: "center",
        textDecoration: "none",
        overflow: "hidden",
      }}
    >
      <pre
        style={{
          fontFamily: "monospace",
          fontSize: "clamp(3px, 0.7vw, 5px)",
          lineHeight: 1.15,
          userSelect: "none",
          margin: 0,
          padding: 0,
          whiteSpace: "pre",
          filter:
            "drop-shadow(0 0 6px rgba(155, 92, 255, 0.5)) drop-shadow(0 0 12px rgba(255, 79, 216, 0.25))",
        }}
      >
        {PRIME_ASCII_MINI.map((line, lineIdx) => {
          const lineStart = globalIdx;
          return (
            <div key={lineIdx} style={{ whiteSpace: "pre" }}>
              {line.split("").map((char, charIdx) => {
                const isVis = char !== " " && char !== "\n";
                if (isVis) {
                  const t = (lineStart + charIdx) / (totalVisible || 1);
                  globalIdx++;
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
    </a>
  );
}
