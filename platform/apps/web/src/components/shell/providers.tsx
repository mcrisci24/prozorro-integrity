"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MotionConfig } from "motion/react";
import { useState, type ReactNode } from "react";
import { PrefsProvider } from "@/lib/prefs";

export function Providers({ children }: { children: ReactNode }) {
  const [qc] = useState(
    () =>
      new QueryClient({
        defaultOptions: { queries: { refetchOnWindowFocus: false } },
      }),
  );
  return (
    <QueryClientProvider client={qc}>
      <PrefsProvider>
        {/* reducedMotion="user": every Motion animation honours prefers-reduced-motion */}
        <MotionConfig reducedMotion="user">{children}</MotionConfig>
      </PrefsProvider>
    </QueryClientProvider>
  );
}
