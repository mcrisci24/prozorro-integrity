import type { Metadata } from "next";
import { Suspense } from "react";
import { AmcuView } from "@/components/sections/amcu-view";

export const metadata: Metadata = { title: "AMCU check" };

export default function Page() {
  return (
    <Suspense fallback={<div className="skeleton h-64 rounded-3xl" />}>
      <AmcuView />
    </Suspense>
  );
}
