import type { Metadata } from "next";
import { Suspense } from "react";
import { CounterpartyView } from "@/components/sections/business-view";

export const metadata: Metadata = { title: "Counterparty check" };

export default function Page() {
  return (
    <Suspense fallback={<div className="skeleton h-64 rounded-3xl" />}>
      <CounterpartyView />
    </Suspense>
  );
}
