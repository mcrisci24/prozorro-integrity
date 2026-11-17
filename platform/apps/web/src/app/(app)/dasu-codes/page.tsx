import type { Metadata } from "next";
import { Suspense } from "react";
import { DasuView } from "@/components/sections/dasu-view";

export const metadata: Metadata = { title: "DASU codes" };

export default function Page() {
  return (
    <Suspense fallback={<div className="skeleton h-64 rounded-3xl" />}>
      <DasuView />
    </Suspense>
  );
}
