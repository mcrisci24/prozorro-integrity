import type { Metadata } from "next";
import { Suspense } from "react";
import { RegistersView } from "@/components/sections/registers-view";

export const metadata: Metadata = { title: "Registers" };

export default function Page() {
  return (
    <Suspense fallback={<div className="skeleton h-64 rounded-3xl" />}>
      <RegistersView />
    </Suspense>
  );
}
