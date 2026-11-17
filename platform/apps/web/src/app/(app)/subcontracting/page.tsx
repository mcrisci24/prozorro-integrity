import type { Metadata } from "next";
import { Suspense } from "react";
import { SubcontractingView } from "@/components/sections/subcontracting-view";

export const metadata: Metadata = { title: "Subcontracting" };

export default function Page() {
  return (
    <Suspense fallback={<div className="skeleton h-64 rounded-3xl" />}>
      <SubcontractingView />
    </Suspense>
  );
}
