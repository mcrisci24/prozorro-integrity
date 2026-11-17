import type { Metadata } from "next";
import { Suspense } from "react";
import { QuietView } from "@/components/sections/quiet-view";

export const metadata: Metadata = { title: "Quiet markets" };

export default function Page() {
  return (
    <Suspense fallback={<div className="skeleton h-64 rounded-3xl" />}>
      <QuietView />
    </Suspense>
  );
}
