import type { Metadata } from "next";
import { Suspense } from "react";
import { XRayView } from "@/components/xray/xray-view";

export const metadata: Metadata = { title: "Tender X-ray" };

async function Inner({ params }: { params: Promise<{ tid: string }> }) {
  const { tid } = await params;
  return <XRayView tid={tid} />;
}

export default function Page({ params }: { params: Promise<{ tid: string }> }) {
  return (
    <Suspense fallback={<div className="skeleton h-64 rounded-3xl" />}>
      <Inner params={params} />
    </Suspense>
  );
}
