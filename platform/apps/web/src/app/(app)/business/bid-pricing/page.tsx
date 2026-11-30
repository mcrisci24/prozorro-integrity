import type { Metadata } from "next";
import { Suspense } from "react";
import { BidPricingView } from "@/components/sections/business-view";

export const metadata: Metadata = { title: "Bid pricing" };

export default function Page() {
  return (
    <Suspense fallback={<div className="skeleton h-64 rounded-3xl" />}>
      <BidPricingView />
    </Suspense>
  );
}
