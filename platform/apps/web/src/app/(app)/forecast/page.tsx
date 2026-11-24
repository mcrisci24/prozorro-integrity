import type { Metadata } from "next";
import { Suspense } from "react";
import { ForecastView } from "@/components/sections/forecast-view";

export const metadata: Metadata = { title: "Sanction forecast" };

export default function Page() {
  return (
    <Suspense fallback={<div className="skeleton h-64 rounded-3xl" />}>
      <ForecastView />
    </Suspense>
  );
}
