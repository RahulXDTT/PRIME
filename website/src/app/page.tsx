"use client";

import {
  Shield,
  FileText,
  BarChart3,
  Cpu,
  Lock,
  Zap,
  Github,
  Terminal,
  ArrowRight,
  ChevronDown,
  Database,
  FileSpreadsheet,
  WifiOff,
  BookOpen,
  Layers,
  Box,
} from "lucide-react";
import PixelWaveBackground from "@/components/PixelWaveBackground";
import PrimeLogo from "@/components/PrimeLogo";
import NavLogo from "@/components/NavLogo";
import TerminalDemo from "@/components/TerminalDemo";
import AnimatedCounter from "@/components/AnimatedCounter";
import FadeIn from "@/components/FadeIn";

const FEATURES = [
  {
    icon: FileText,
    title: "PDF Extraction",
    description:
      "Extract text and tables from annual report PDFs using PyMuPDF + pdfplumber with precision.",
  },
  {
    icon: Database,
    title: "Structured Financials",
    description:
      "Heuristic + LLM-assisted extraction of P&L, balance sheet, and cash flow line items.",
  },
  {
    icon: BarChart3,
    title: "Ratio Computation",
    description:
      "Automatic calculation of ROE, ROA, D/E, margins, and 20+ financial ratios.",
  },
  {
    icon: FileSpreadsheet,
    title: "Excel Models",
    description:
      "Auto-generated .xlsx workbooks with Inputs, Ratios, and Summary sheets.",
  },
  {
    icon: Shield,
    title: "SEBI Guardrails",
    description:
      "Built-in compliance — refuses buy/sell/hold recommendations, target prices, and portfolio advice.",
  },
  {
    icon: WifiOff,
    title: "Offline-First",
    description:
      "Runs entirely on your machine. No data leaves your system. Complete air-gap support.",
  },
];

const ARCHITECTURE_STEPS = [
  { icon: FileText, label: "PDF Input", description: "Annual Reports" },
  { icon: Cpu, label: "PDF Parser", description: "PyMuPDF + pdfplumber" },
  { icon: Layers, label: "Financials", description: "Regex → LLM fallback" },
  { icon: BarChart3, label: "Ratios", description: "20+ computed metrics" },
  { icon: BookOpen, label: "Report", description: "Markdown + SEBI disclaimers" },
  { icon: FileSpreadsheet, label: "Excel", description: ".xlsx workbook" },
];

const STATS = [
  { value: 100, suffix: "%", label: "Offline" },
  { value: 20, suffix: "+", label: "Financial Ratios" },
  { value: 248, suffix: "", label: "Max Pages Parsed" },
  { value: 0, suffix: "", label: "Data Sent Externally", prefix: "" },
];

export default function Home() {
  return (
    <div
      style={{
        position: "relative",
        minHeight: "100vh",
        backgroundColor: "#050510",
        color: "#fff",
        overflowX: "hidden",
      }}
    >
      <PixelWaveBackground />

      {/* Ambient glow orbs */}
      <div
        style={{
          position: "fixed",
          top: "25%",
          left: "-128px",
          width: "384px",
          height: "384px",
          background: "rgba(147, 51, 234, 0.1)",
          borderRadius: "50%",
          filter: "blur(128px)",
          pointerEvents: "none",
        }}
      />
      <div
        style={{
          position: "fixed",
          bottom: "25%",
          right: "-128px",
          width: "384px",
          height: "384px",
          background: "rgba(219, 39, 119, 0.1)",
          borderRadius: "50%",
          filter: "blur(128px)",
          pointerEvents: "none",
        }}
      />

      {/* ====== NAVIGATION ====== */}
      <nav
        style={{
          position: "fixed",
          top: 0,
          left: 0,
          right: 0,
          zIndex: 50,
          borderBottom: "1px solid rgba(255,255,255,0.05)",
          backgroundColor: "rgba(5, 5, 16, 0.8)",
          backdropFilter: "blur(24px)",
          WebkitBackdropFilter: "blur(24px)",
        }}
      >
        <div
          style={{
            maxWidth: "1100px",
            margin: "0 auto",
            padding: "0 20px",
            height: "64px",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
          }}
        >
          <NavLogo />

          {/* Desktop nav links — hidden on mobile via CSS media query */}
          <div className="nav-links-desktop" style={{ display: "flex", alignItems: "center", gap: "32px" }}>
            {["Features", "Demo", "Architecture", "Quick Start"].map((item) => (
              <a
                key={item}
                href={`#${item.toLowerCase().replace(" ", "")}`}
                style={{
                  fontSize: "14px",
                  color: "rgba(161, 161, 170, 1)",
                  textDecoration: "none",
                  transition: "color 0.2s",
                }}
                onMouseEnter={(e) => (e.currentTarget.style.color = "#fff")}
                onMouseLeave={(e) => (e.currentTarget.style.color = "rgba(161, 161, 170, 1)")}
              >
                {item}
              </a>
            ))}
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
            <a
              href="https://github.com/RahulXDTT/PRIME"
              target="_blank"
              rel="noopener noreferrer"
              className="ghost-button"
              style={{
                borderRadius: "8px",
                padding: "8px 12px",
                fontSize: "14px",
                color: "#d4d4d8",
                display: "flex",
                alignItems: "center",
                gap: "8px",
                textDecoration: "none",
              }}
            >
              <Github style={{ width: "16px", height: "16px" }} />
              <span className="nav-text-desktop">GitHub</span>
            </a>
            <a
              href="#quickstart"
              className="glow-button"
              style={{
                borderRadius: "8px",
                padding: "8px 16px",
                fontSize: "14px",
                fontWeight: 500,
                color: "#fff",
                textDecoration: "none",
              }}
            >
              Get Started
            </a>
          </div>
        </div>
      </nav>

      {/* ====== HERO SECTION ====== */}
      <section
        style={{
          position: "relative",
          zIndex: 10,
          paddingTop: "clamp(120px, 20vw, 200px)",
          paddingBottom: "clamp(60px, 10vw, 120px)",
        }}
      >
        <div
          style={{
            maxWidth: "900px",
            margin: "0 auto",
            padding: "0 20px",
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            textAlign: "center",
          }}
        >
          {/* Badge */}
          <div
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: "8px",
              padding: "8px 20px",
              borderRadius: "9999px",
              border: "1px solid rgba(155, 92, 255, 0.2)",
              background: "rgba(155, 92, 255, 0.05)",
              marginBottom: "40px",
            }}
          >
            <div
              style={{
                width: "8px",
                height: "8px",
                borderRadius: "50%",
                backgroundColor: "#4ade80",
                animation: "pulse-glow 2s ease-in-out infinite",
              }}
            />
            <span style={{ fontSize: "12px", fontWeight: 500, color: "#c4a0ff" }}>
              Offline · SEBI-safe · Deterministic
            </span>
          </div>

          {/* ASCII Logo */}
          <div style={{ width: "100%", display: "flex", justifyContent: "center", marginBottom: "48px", overflow: "visible" }}>
            <PrimeLogo />
          </div>

          {/* Tagline */}
          <h1
            style={{
              fontSize: "clamp(28px, 6vw, 64px)",
              fontWeight: 700,
              letterSpacing: "-0.03em",
              lineHeight: 1.1,
              maxWidth: "800px",
              marginBottom: "24px",
            }}
          >
            <span className="gradient-text">Financial Intelligence</span>
            <br />
            <span style={{ color: "rgba(255,255,255,0.9)" }}>
              for Indian Annual Reports
            </span>
          </h1>

          <p
            style={{
              fontSize: "clamp(15px, 2.5vw, 20px)",
              color: "#a1a1aa",
              maxWidth: "600px",
              margin: "0 auto 48px",
              lineHeight: 1.7,
            }}
          >
            Processing Reports for Intelligence, Metrics &amp; Extraction.
            An offline-first,{" "}
            <span
              style={{
                fontFamily: "'Bitcount Prop Double Ink', sans-serif",
                color: "#ff4f6f",
                fontWeight: 600,
                fontSize: "1.1em",
                letterSpacing: "0.04em",
                textShadow:
                  "0 0 8px rgba(255, 79, 111, 0.8), 0 0 20px rgba(255, 79, 111, 0.5), 0 0 40px rgba(255, 79, 216, 0.35)",
              }}
            >
              SEBI-compliant analysis agent
            </span>{" "}
            that extracts, structures, and reports financial data with deterministic precision.
          </p>

          {/* CTA Buttons */}
          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              alignItems: "center",
              justifyContent: "center",
              gap: "16px",
              marginBottom: "48px",
            }}
          >
            <a
              href="#quickstart"
              className="glow-button"
              style={{
                borderRadius: "12px",
                padding: "14px 32px",
                fontSize: "16px",
                fontWeight: 600,
                color: "#fff",
                display: "flex",
                alignItems: "center",
                gap: "10px",
                textDecoration: "none",
              }}
            >
              <Terminal style={{ width: "20px", height: "20px" }} />
              Get Started
              <ArrowRight style={{ width: "16px", height: "16px" }} />
            </a>
            <a
              href="#demo"
              className="ghost-button"
              style={{
                borderRadius: "12px",
                padding: "14px 32px",
                fontSize: "16px",
                fontWeight: 500,
                color: "#d4d4d8",
                display: "flex",
                alignItems: "center",
                gap: "10px",
                textDecoration: "none",
              }}
            >
              Watch Demo
              <ChevronDown style={{ width: "16px", height: "16px" }} />
            </a>
          </div>

          {/* Quick install */}
          <div
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: "12px",
              padding: "12px 24px",
              borderRadius: "12px",
              backgroundColor: "rgba(0,0,0,0.4)",
              border: "1px solid rgba(255,255,255,0.05)",
              backdropFilter: "blur(8px)",
            }}
          >
            <span style={{ color: "#4ade80", fontFamily: "monospace", fontSize: "14px" }}>$</span>
            <code style={{ fontFamily: "monospace", fontSize: "clamp(12px, 2vw, 14px)", color: "#d4d4d8" }}>
              pip install prime-agent
            </code>
            <button
              onClick={() => navigator.clipboard?.writeText("pip install prime-agent")}
              style={{
                background: "none",
                border: "none",
                color: "#71717a",
                cursor: "pointer",
                padding: "4px",
                display: "flex",
              }}
              title="Copy to clipboard"
            >
              <svg style={{ width: "16px", height: "16px" }} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <rect x="9" y="9" width="13" height="13" rx="2" />
                <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
              </svg>
            </button>
          </div>
        </div>
      </section>

      {/* ====== STATS SECTION ====== */}
      <section style={{ position: "relative", zIndex: 10, padding: "clamp(48px, 8vw, 100px) 0" }}>
        <div style={{ maxWidth: "900px", margin: "0 auto", padding: "0 20px" }}>
          <div className="section-divider" style={{ marginBottom: "clamp(32px, 6vw, 64px)" }} />
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(2, 1fr)",
              gap: "clamp(24px, 4vw, 48px)",
              textAlign: "center",
            }}
          >
            {STATS.map((stat, i) => (
              <div key={i} style={{ display: "flex", flexDirection: "column", alignItems: "center" }}>
                <div
                  className="gradient-text"
                  style={{
                    fontSize: "clamp(28px, 5vw, 48px)",
                    fontWeight: 700,
                    marginBottom: "8px",
                  }}
                >
                  <AnimatedCounter
                    end={stat.value}
                    suffix={stat.suffix}
                    prefix={stat.prefix}
                  />
                </div>
                <div style={{ fontSize: "clamp(12px, 2vw, 14px)", color: "#71717a", fontWeight: 500 }}>
                  {stat.label}
                </div>
              </div>
            ))}
          </div>
          <div className="section-divider" style={{ marginTop: "clamp(32px, 6vw, 64px)" }} />
        </div>
      </section>

      {/* ====== FEATURES SECTION ====== */}
      <section id="features" style={{ position: "relative", zIndex: 10, padding: "clamp(48px, 8vw, 100px) 0" }}>
        <div style={{ maxWidth: "1100px", margin: "0 auto", padding: "0 20px" }}>
          <div style={{ textAlign: "center", marginBottom: "clamp(40px, 6vw, 64px)" }}>
            <h2
              style={{
                fontSize: "clamp(24px, 5vw, 44px)",
                fontWeight: 700,
                letterSpacing: "-0.02em",
                marginBottom: "16px",
              }}
            >
              Built for{" "}
              <span className="gradient-text">Indian Financial Analysis</span>
            </h2>
            <p style={{ fontSize: "clamp(15px, 2.5vw, 18px)", color: "#a1a1aa", maxWidth: "600px", margin: "0 auto" }}>
              Every feature designed with SEBI compliance, Ind AS standards,
              and Indian corporate reporting in mind.
            </p>
          </div>

          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fill, minmax(min(100%, 300px), 1fr))",
              gap: "20px",
            }}
          >
            {FEATURES.map((feature, i) => (
              <div
                key={i}
                className="glass-card"
                style={{
                  borderRadius: "16px",
                  padding: "clamp(20px, 3vw, 28px)",
                  cursor: "default",
                }}
              >
                <div
                  className="feature-icon"
                  style={{
                    width: "48px",
                    height: "48px",
                    borderRadius: "12px",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    marginBottom: "16px",
                  }}
                >
                  <feature.icon style={{ width: "22px", height: "22px", color: "#c4a0ff" }} />
                </div>
                <h3 style={{ fontSize: "17px", fontWeight: 600, color: "#fff", marginBottom: "8px" }}>
                  {feature.title}
                </h3>
                <p style={{ fontSize: "14px", color: "#a1a1aa", lineHeight: 1.6 }}>
                  {feature.description}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ====== DEMO SECTION ====== */}
      <section id="demo" style={{ position: "relative", zIndex: 10, padding: "clamp(48px, 8vw, 100px) 0" }}>
        <div style={{ maxWidth: "1100px", margin: "0 auto", padding: "0 20px" }}>
          <div
            className="demo-grid"
            style={{
              display: "grid",
              gap: "clamp(32px, 5vw, 48px)",
              alignItems: "center",
            }}
          >
            <div>
              <h2
                style={{
                  fontSize: "clamp(24px, 5vw, 40px)",
                  fontWeight: 700,
                  letterSpacing: "-0.02em",
                  marginBottom: "24px",
                }}
              >
                See it in <span className="gradient-text">Action</span>
              </h2>
              <p style={{ fontSize: "clamp(15px, 2.5vw, 18px)", color: "#a1a1aa", marginBottom: "32px", lineHeight: 1.7 }}>
                A single command extracts, structures, computes ratios, and
                generates both a Markdown report and an Excel workbook — all
                SEBI-compliant, all offline.
              </p>

              <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
                {[
                  { icon: Lock, text: "Zero data exfiltration — runs 100% local" },
                  { icon: Zap, text: "Sub-minute analysis for 200+ page reports" },
                  { icon: Box, text: "Docker sandbox for custom analysis scripts" },
                ].map((item, i) => (
                  <div key={i} style={{ display: "flex", alignItems: "center", gap: "16px" }}>
                    <div
                      style={{
                        width: "40px",
                        height: "40px",
                        minWidth: "40px",
                        borderRadius: "8px",
                        background: "rgba(155, 92, 255, 0.1)",
                        border: "1px solid rgba(155, 92, 255, 0.2)",
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "center",
                      }}
                    >
                      <item.icon style={{ width: "16px", height: "16px", color: "#c4a0ff" }} />
                    </div>
                    <span style={{ fontSize: "14px", color: "#d4d4d8" }}>{item.text}</span>
                  </div>
                ))}
              </div>
            </div>

            <div>
              <TerminalDemo />
            </div>
          </div>
        </div>
      </section>

      {/* ====== ARCHITECTURE SECTION ====== */}
      <section id="architecture" style={{ position: "relative", zIndex: 10, padding: "clamp(48px, 8vw, 100px) 0" }}>
        <div style={{ maxWidth: "1100px", margin: "0 auto", padding: "0 20px" }}>
          <div style={{ textAlign: "center", marginBottom: "clamp(40px, 6vw, 64px)" }}>
            <h2
              style={{
                fontSize: "clamp(24px, 5vw, 44px)",
                fontWeight: 700,
                letterSpacing: "-0.02em",
                marginBottom: "16px",
              }}
            >
              <span className="gradient-text">Pipeline</span> Architecture
            </h2>
            <p style={{ fontSize: "clamp(15px, 2.5vw, 18px)", color: "#a1a1aa", maxWidth: "600px", margin: "0 auto" }}>
              A modular, deterministic pipeline from PDF input to structured outputs.
            </p>
          </div>

          {/* Pipeline flow — wraps on mobile */}
          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              justifyContent: "center",
              alignItems: "center",
              gap: "12px",
              marginBottom: "clamp(40px, 6vw, 64px)",
            }}
          >
            {ARCHITECTURE_STEPS.map((step, i) => (
              <div key={i} style={{ display: "flex", alignItems: "center", gap: "12px" }}>
                <div
                  className="glass-card"
                  style={{
                    borderRadius: "12px",
                    padding: "clamp(14px, 2vw, 20px)",
                    textAlign: "center",
                    minWidth: "100px",
                    cursor: "default",
                  }}
                >
                  <step.icon style={{ width: "22px", height: "22px", color: "#c4a0ff", margin: "0 auto 6px" }} />
                  <div style={{ fontSize: "13px", fontWeight: 600, color: "#fff", marginBottom: "2px" }}>
                    {step.label}
                  </div>
                  <div style={{ fontSize: "10px", color: "#71717a" }}>
                    {step.description}
                  </div>
                </div>
                {i < ARCHITECTURE_STEPS.length - 1 && (
                  <ArrowRight
                    className="pipeline-arrow"
                    style={{ width: "14px", height: "14px", color: "rgba(155, 92, 255, 0.4)", flexShrink: 0 }}
                  />
                )}
              </div>
            ))}
          </div>

          {/* Module grid */}
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fill, minmax(min(100%, 200px), 1fr))",
              gap: "16px",
            }}
          >
            {[
              { title: "agent/", desc: "Controller, state, guardrails" },
              { title: "tools/", desc: "PDF, financials, Excel, sandbox" },
              { title: "llm/", desc: "Ollama client, prompts, skills" },
              { title: "skills/", desc: "Ind AS, SEBI, user custom" },
            ].map((mod, i) => (
              <div
                key={i}
                className="glass-card"
                style={{ borderRadius: "12px", padding: "20px", cursor: "default" }}
              >
                <code style={{ fontSize: "14px", fontFamily: "monospace", fontWeight: 600, color: "#c4a0ff" }}>
                  {mod.title}
                </code>
                <p style={{ fontSize: "12px", color: "#71717a", marginTop: "8px" }}>{mod.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ====== QUICKSTART SECTION ====== */}
      <section id="quickstart" style={{ position: "relative", zIndex: 10, padding: "clamp(48px, 8vw, 100px) 0" }}>
        <div style={{ maxWidth: "800px", margin: "0 auto", padding: "0 20px" }}>
          <div style={{ textAlign: "center", marginBottom: "48px" }}>
            <h2
              style={{
                fontSize: "clamp(24px, 5vw, 44px)",
                fontWeight: 700,
                letterSpacing: "-0.02em",
                marginBottom: "16px",
              }}
            >
              Get Started in <span className="gradient-text">60 Seconds</span>
            </h2>
            <p style={{ fontSize: "clamp(15px, 2.5vw, 18px)", color: "#a1a1aa" }}>
              Three commands. That&apos;s all it takes.
            </p>
          </div>

          <div
            className="terminal-window"
            style={{ borderRadius: "16px", overflow: "hidden" }}
          >
            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: "8px",
                padding: "12px 20px",
                borderBottom: "1px solid rgba(255,255,255,0.05)",
                background: "rgba(0,0,0,0.3)",
              }}
            >
              <div style={{ display: "flex", gap: "6px" }}>
                <div style={{ width: "12px", height: "12px", borderRadius: "50%", background: "rgba(239, 68, 68, 0.8)" }} />
                <div style={{ width: "12px", height: "12px", borderRadius: "50%", background: "rgba(234, 179, 8, 0.8)" }} />
                <div style={{ width: "12px", height: "12px", borderRadius: "50%", background: "rgba(34, 197, 94, 0.8)" }} />
              </div>
              <span style={{ fontSize: "12px", color: "#52525b", fontFamily: "monospace", marginLeft: "8px" }}>
                quickstart
              </span>
            </div>

            <div
              style={{
                padding: "clamp(16px, 3vw, 24px)",
                fontFamily: "monospace",
                fontSize: "clamp(11px, 2vw, 14px)",
                lineHeight: 1.8,
                overflowX: "auto",
                WebkitOverflowScrolling: "touch",
              }}
            >
              <div style={{ color: "#71717a", marginBottom: "4px" }}># Clone &amp; install</div>
              <div style={{ color: "#fff", whiteSpace: "nowrap" }}>
                <span style={{ color: "#4ade80" }}>$</span> git clone https://github.com/RahulXDTT/PRIME.git &amp;&amp; cd PRIME
              </div>
              <div style={{ color: "#fff" }}>
                <span style={{ color: "#4ade80" }}>$</span> pip install -e .
              </div>
              <div style={{ color: "#71717a", marginTop: "16px", marginBottom: "4px" }}># Analyze a PDF</div>
              <div style={{ color: "#fff", whiteSpace: "nowrap" }}>
                <span style={{ color: "#4ade80" }}>$</span> prime analyze-pdf annual_report.pdf --company{" "}
                <span style={{ color: "#c4a0ff" }}>&quot;Infosys&quot;</span> --excel
              </div>
              <div style={{ color: "#71717a", marginTop: "16px", marginBottom: "4px" }}># Interactive chat (requires Ollama)</div>
              <div style={{ color: "#fff" }}>
                <span style={{ color: "#4ade80" }}>$</span> prime chat --model qwen2.5:3b
              </div>
            </div>
          </div>

          {/* Requirements */}
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(3, 1fr)",
              gap: "clamp(12px, 2vw, 16px)",
              marginTop: "clamp(32px, 5vw, 48px)",
            }}
          >
            {[
              { icon: Cpu, label: "Python 3.10+", desc: "Runtime" },
              { icon: Box, label: "Ollama", desc: "LLM Backend" },
              { icon: Layers, label: "Docker", desc: "Optional Sandbox" },
            ].map((req, i) => (
              <div
                key={i}
                className="glass-card"
                style={{ borderRadius: "12px", padding: "clamp(14px, 2vw, 20px)", textAlign: "center" }}
              >
                <req.icon style={{ width: "22px", height: "22px", color: "#c4a0ff", margin: "0 auto 8px" }} />
                <div style={{ fontSize: "clamp(12px, 2vw, 14px)", fontWeight: 600, color: "#fff" }}>{req.label}</div>
                <div style={{ fontSize: "11px", color: "#71717a" }}>{req.desc}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ====== SEBI COMPLIANCE SECTION ====== */}
      <section style={{ position: "relative", zIndex: 10, padding: "clamp(48px, 8vw, 100px) 0" }}>
        <div style={{ maxWidth: "1100px", margin: "0 auto", padding: "0 20px" }}>
          <div
            className="glass-card"
            style={{
              borderRadius: "clamp(16px, 3vw, 24px)",
              padding: "clamp(24px, 5vw, 80px)",
              position: "relative",
              overflow: "hidden",
            }}
          >
            {/* Background glow */}
            <div
              style={{
                position: "absolute",
                top: 0,
                right: 0,
                width: "384px",
                height: "384px",
                background: "rgba(147, 51, 234, 0.1)",
                borderRadius: "50%",
                filter: "blur(120px)",
                pointerEvents: "none",
              }}
            />

            <div
              className="sebi-grid"
              style={{
                position: "relative",
                display: "grid",
                gap: "clamp(32px, 5vw, 48px)",
                alignItems: "center",
              }}
            >
              <div>
                <div
                  style={{
                    display: "inline-flex",
                    alignItems: "center",
                    gap: "8px",
                    padding: "4px 12px",
                    borderRadius: "9999px",
                    border: "1px solid rgba(52, 211, 153, 0.2)",
                    background: "rgba(52, 211, 153, 0.05)",
                    marginBottom: "20px",
                  }}
                >
                  <Shield style={{ width: "14px", height: "14px", color: "#4ade80" }} />
                  <span style={{ fontSize: "12px", fontWeight: 500, color: "#6ee7b7" }}>
                    Compliance Built-In
                  </span>
                </div>

                <h2 style={{ fontSize: "clamp(24px, 5vw, 40px)", fontWeight: 700, marginBottom: "24px", color: "#fff" }}>
                  SEBI-Safe by Design
                </h2>
                <p style={{ fontSize: "clamp(15px, 2.5vw, 18px)", color: "#a1a1aa", lineHeight: 1.7 }}>
                  PRIME is engineered with regulatory compliance at its core.
                  Guardrails are enforced at both the prompt and response level —
                  not as an afterthought, but as architecture.
                </p>
              </div>

              <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
                {[
                  "Never provides buy/sell/hold recommendations",
                  "No target prices, stop losses, or portfolio advice",
                  "All outputs carry mandatory educational disclaimers",
                  "Guardrails enforced at prompt and response level",
                  "Ind AS standards compliance for financial extraction",
                ].map((item, i) => (
                  <div
                    key={i}
                    style={{
                      display: "flex",
                      alignItems: "flex-start",
                      gap: "12px",
                      padding: "clamp(10px, 2vw, 14px)",
                      borderRadius: "12px",
                      backgroundColor: "rgba(255,255,255,0.02)",
                      border: "1px solid rgba(255,255,255,0.05)",
                    }}
                  >
                    <div
                      style={{
                        width: "20px",
                        height: "20px",
                        minWidth: "20px",
                        borderRadius: "50%",
                        background: "rgba(52, 211, 153, 0.1)",
                        border: "1px solid rgba(52, 211, 153, 0.2)",
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "center",
                        marginTop: "2px",
                      }}
                    >
                      <svg
                        style={{ width: "12px", height: "12px", color: "#4ade80" }}
                        fill="none"
                        viewBox="0 0 24 24"
                        stroke="currentColor"
                        strokeWidth={3}
                      >
                        <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
                      </svg>
                    </div>
                    <span style={{ fontSize: "14px", color: "#d4d4d8" }}>{item}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ====== CTA SECTION ====== */}
      <section style={{ position: "relative", zIndex: 10, padding: "clamp(60px, 10vw, 120px) 0" }}>
        <div style={{ maxWidth: "800px", margin: "0 auto", padding: "0 20px", textAlign: "center" }}>
          <h2
            style={{
              fontSize: "clamp(24px, 5vw, 44px)",
              fontWeight: 700,
              letterSpacing: "-0.02em",
              marginBottom: "24px",
            }}
          >
            Ready to <span className="gradient-text">Analyze</span>?
          </h2>
          <p style={{ fontSize: "clamp(15px, 2.5vw, 18px)", color: "#a1a1aa", marginBottom: "48px", maxWidth: "500px", margin: "0 auto 48px" }}>
            Start extracting insights from Indian annual reports today.
            Fully open source. Fully offline. Fully compliant.
          </p>

          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              alignItems: "center",
              justifyContent: "center",
              gap: "16px",
            }}
          >
            <a
              href="https://github.com/RahulXDTT/PRIME"
              target="_blank"
              rel="noopener noreferrer"
              className="glow-button"
              style={{
                borderRadius: "12px",
                padding: "14px 32px",
                fontSize: "16px",
                fontWeight: 600,
                color: "#fff",
                display: "flex",
                alignItems: "center",
                gap: "10px",
                textDecoration: "none",
              }}
            >
              <Github style={{ width: "20px", height: "20px" }} />
              View on GitHub
              <ArrowRight style={{ width: "16px", height: "16px" }} />
            </a>
            <a
              href="#quickstart"
              className="ghost-button"
              style={{
                borderRadius: "12px",
                padding: "14px 32px",
                fontSize: "16px",
                fontWeight: 500,
                color: "#d4d4d8",
                textDecoration: "none",
              }}
            >
              Read the Docs
            </a>
          </div>
        </div>
      </section>

      {/* ====== FOOTER ====== */}
      <footer
        style={{
          position: "relative",
          zIndex: 10,
          borderTop: "1px solid rgba(255,255,255,0.05)",
          padding: "clamp(32px, 5vw, 48px) 0",
        }}
      >
        <div style={{ maxWidth: "1100px", margin: "0 auto", padding: "0 20px" }}>
          <div
            style={{
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              gap: "16px",
              textAlign: "center",
            }}
          >
            <div style={{ display: "flex", alignItems: "center", gap: "12px", flexWrap: "wrap", justifyContent: "center" }}>
              <div
                style={{
                  width: "28px",
                  height: "28px",
                  borderRadius: "8px",
                  background: "linear-gradient(135deg, #9b5cff, #ff4fd8)",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  boxShadow: "0 4px 12px rgba(155, 92, 255, 0.3)",
                  flexShrink: 0,
                }}
              >
                <Zap style={{ width: "14px", height: "14px", color: "#fff" }} />
              </div>
              <span style={{ fontWeight: 700, fontSize: "14px" }}>PRIME</span>
              <span style={{ fontSize: "11px", color: "#52525b" }}>
                Processing Reports for Intelligence, Metrics &amp; Extraction
              </span>
            </div>

            <div style={{ display: "flex", alignItems: "center", gap: "12px", fontSize: "12px", color: "#71717a", flexWrap: "wrap", justifyContent: "center" }}>
              <span>MIT License</span>
              <span>·</span>
              <a href="https://github.com/RahulXDTT/PRIME" style={{ color: "#71717a", textDecoration: "none" }}>
                GitHub
              </a>
              <span>·</span>
              <span>Made with deterministic precision</span>
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
}
