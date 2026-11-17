import type { Metadata } from "next";
import { Suspense } from "react";
import { ModelsView } from "@/components/sections/models-view";

export const metadata: Metadata = { title: "Model performance" };

export default function Page() {
  return (
    <Suspense fallback={<div className="skeleton h-64 rounded-3xl" />}>
      <ModelsView />
    </Suspense>
  );
}
