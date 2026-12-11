"use client";

import { ArrowUpRight, Play } from "lucide-react";
import type { ReactNode } from "react";

export function TryDemoLink({
  className = "button button-secondary",
  children = "Try demo",
  showPlayIcon = true,
}: {
  className?: string;
  children?: ReactNode;
  showPlayIcon?: boolean;
}) {
  const demoUrl = process.env.NEXT_PUBLIC_DEMO_URL ?? "http://localhost:8501";
  const demoTarget = `${demoUrl}${demoUrl.includes("?") ? "&" : "?"}try_demo=1`;

  return (
    <a
      className={className}
      href={demoTarget}
      onClick={(event) => {
        const target = new URL(demoTarget);
        target.searchParams.set(
          "theme",
          document.documentElement.dataset.theme === "light" ? "light" : "dark",
        );
        event.currentTarget.href = target.toString();
      }}
    >
      {showPlayIcon && <Play size={11} fill="currentColor" />}
      {children}
      <ArrowUpRight size={13} />
    </a>
  );
}
