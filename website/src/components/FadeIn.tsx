"use client";

import { ReactNode } from "react";

interface FadeInProps {
  children: ReactNode;
  className?: string;
  delay?: number;
  direction?: "up" | "down" | "left" | "right" | "none";
}

export default function FadeIn({
  children,
  className = "",
}: FadeInProps) {
  // Render children directly — no opacity tricks, no IntersectionObserver.
  // This guarantees content is always visible.
  return (
    <div className={className}>
      {children}
    </div>
  );
}
