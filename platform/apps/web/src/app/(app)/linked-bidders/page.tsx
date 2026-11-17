import type { Metadata } from "next";
import { Suspense } from "react";
import { LinkedView } from "@/components/sections/linked-view";

export const metadata: Metadata = { title: "Linked bidders" };

export default function Page() {
  return (
    <Suspense fallback={<div className="skeleton h-64 rounded-3xl" />}>
      <LinkedView />
    </Suspense>
  );
}
