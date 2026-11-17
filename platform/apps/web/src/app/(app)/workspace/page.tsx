import type { Metadata } from "next";
import { Suspense } from "react";
import { WorkspaceView } from "@/components/sections/workspace-view";

export const metadata: Metadata = { title: "Cases & monitoring" };

export default function Page() {
  return (
    <Suspense fallback={<div className="skeleton h-64 rounded-3xl" />}>
      <WorkspaceView />
    </Suspense>
  );
}
