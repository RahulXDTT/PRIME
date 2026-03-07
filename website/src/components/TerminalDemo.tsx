"use client";

import { useEffect, useState, useRef } from "react";

interface TerminalLine {
  text: string;
  type: "command" | "output" | "success" | "dim" | "prompt";
  delay: number;
}

const TERMINAL_LINES: TerminalLine[] = [
  { text: "$ prime analyze-pdf annual_report_2024.pdf --excel", type: "command", delay: 0 },
  { text: "✔ Ready. Offline · SEBI-safe · Deterministic", type: "success", delay: 600 },
  { text: "", type: "dim", delay: 800 },
  { text: "▸ Parsing PDF (248 pages)...", type: "output", delay: 1000 },
  { text: "  ├─ Extracted 186 tables via pdfplumber", type: "dim", delay: 1600 },
  { text: "  ├─ Text extraction complete (PyMuPDF)", type: "dim", delay: 2000 },
  { text: "  └─ Indexed 42 financial tables", type: "dim", delay: 2400 },
  { text: "", type: "dim", delay: 2600 },
  { text: "▸ Structuring financials...", type: "output", delay: 2800 },
  { text: "  ├─ P&L: ₹12,847 Cr revenue (+18.3% YoY)", type: "dim", delay: 3400 },
  { text: "  ├─ Balance Sheet: ₹45,230 Cr total assets", type: "dim", delay: 3800 },
  { text: "  └─ Cash Flow: ₹3,120 Cr operating CF", type: "dim", delay: 4200 },
  { text: "", type: "dim", delay: 4400 },
  { text: "▸ Computing ratios...", type: "output", delay: 4600 },
  { text: "  ROE: 22.4% | ROA: 9.1% | D/E: 0.32 | OPM: 28.7%", type: "success", delay: 5200 },
  { text: "", type: "dim", delay: 5400 },
  { text: "✔ Report saved: outputs/reports/annual_2024_report.md", type: "success", delay: 5600 },
  { text: "✔ Excel saved: outputs/excels/annual_2024_model.xlsx", type: "success", delay: 6000 },
];

const LINE_COLORS: Record<string, string> = {
  command: "#ffffff",
  success: "#4ade80",
  output: "#c4a0ff",
  dim: "#71717a",
  prompt: "#a1a1aa",
};

export default function TerminalDemo({ className = "" }: { className?: string }) {
  const [visibleLines, setVisibleLines] = useState<number>(0);
  const [cursorVisible, setCursorVisible] = useState(true);
  const terminalRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const timers = TERMINAL_LINES.map((line, i) =>
      setTimeout(() => {
        setVisibleLines(i + 1);
        if (terminalRef.current) {
          terminalRef.current.scrollTop = terminalRef.current.scrollHeight;
        }
      }, line.delay)
    );

    const cursorInterval = setInterval(() => {
      setCursorVisible((v) => !v);
    }, 530);

    return () => {
      timers.forEach(clearTimeout);
      clearInterval(cursorInterval);
    };
  }, []);

  return (
    <div
      className={`terminal-window ${className}`}
      style={{ borderRadius: "12px", overflow: "hidden" }}
    >
      {/* Title bar */}
      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: "8px",
          padding: "10px 16px",
          borderBottom: "1px solid rgba(255,255,255,0.05)",
          background: "rgba(0,0,0,0.3)",
        }}
      >
        <div style={{ display: "flex", gap: "6px" }}>
          <div style={{ width: "10px", height: "10px", borderRadius: "50%", background: "rgba(239, 68, 68, 0.8)" }} />
          <div style={{ width: "10px", height: "10px", borderRadius: "50%", background: "rgba(234, 179, 8, 0.8)" }} />
          <div style={{ width: "10px", height: "10px", borderRadius: "50%", background: "rgba(34, 197, 94, 0.8)" }} />
        </div>
        <span style={{ fontSize: "11px", color: "#52525b", fontFamily: "monospace", marginLeft: "8px" }}>
          prime — zsh
        </span>
      </div>

      {/* Terminal body */}
      <div
        ref={terminalRef}
        style={{
          padding: "clamp(12px, 2vw, 20px)",
          fontFamily: "monospace",
          fontSize: "clamp(10px, 1.8vw, 13px)",
          lineHeight: 1.7,
          overflowY: "auto",
          overflowX: "auto",
          maxHeight: "380px",
          WebkitOverflowScrolling: "touch",
        }}
      >
        {TERMINAL_LINES.slice(0, visibleLines).map((line, i) => (
          <div
            key={i}
            style={{
              color: LINE_COLORS[line.type] || "#a1a1aa",
              fontWeight: line.type === "command" ? 600 : 400,
              minHeight: line.text === "" ? "12px" : "auto",
              whiteSpace: "pre",
              transition: "opacity 0.3s",
            }}
          >
            {line.text}
          </div>
        ))}

        {/* Cursor */}
        <div style={{ display: "flex", alignItems: "center", marginTop: "4px" }}>
          <span style={{ color: "#71717a" }}>$</span>
          <span
            style={{
              marginLeft: "8px",
              width: "8px",
              height: "16px",
              display: "inline-block",
              backgroundColor: cursorVisible ? "#9b5cff" : "transparent",
              transition: "background-color 0.1s",
            }}
          />
        </div>
      </div>
    </div>
  );
}
