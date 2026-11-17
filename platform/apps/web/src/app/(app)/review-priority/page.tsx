import type { Metadata } from "next";
import { Suspense } from "react";
import { PriorityView } from "@/components/sections/priority-view";

export const metadata: Metadata = { title: "Review priority" };

export default function Page() {
  return (
    <Suspense fallback={<div className="skeleton h-64 rounded-3xl" />}>
      <PriorityView />
    </Suspense>
  );
}
