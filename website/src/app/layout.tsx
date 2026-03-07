import type { Metadata, Viewport } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import "./globals.css";

const inter = Inter({
  variable: "--font-inter",
  subsets: ["latin"],
  weight: ["300", "400", "500", "600", "700", "800", "900"],
});

const jetbrainsMono = JetBrains_Mono({
  variable: "--font-jetbrains",
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
});

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  maximumScale: 5,
  viewportFit: "cover",
};

export const metadata: Metadata = {
  title: "PRIME — Processing Reports for Intelligence, Metrics & Extraction",
  description:
    "Offline-first, SEBI-safe financial analysis agent for Indian company annual reports. Extract, analyze, and report with deterministic precision.",
  keywords: [
    "financial analysis",
    "annual report",
    "SEBI",
    "India",
    "PDF extraction",
    "AI agent",
    "offline",
  ],
  openGraph: {
    title: "PRIME — Financial Intelligence Agent",
    description:
      "Offline-first, SEBI-safe financial analysis for Indian annual reports.",
    type: "website",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body
        className={`${inter.variable} ${jetbrainsMono.variable} antialiased`}
      >
        <div className="noise-overlay" />
        {children}
      </body>
    </html>
  );
}
