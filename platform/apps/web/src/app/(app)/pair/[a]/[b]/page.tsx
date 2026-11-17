import type { Metadata } from "next";
import { Suspense } from "react";
import { PairView } from "@/components/sections/entity-views";

export const metadata: Metadata = { title: "Bidder pair" };

async function Inner({ params }: { params: Promise<{ a: string; b: string }> }) {
  const p = await params;
  return <PairView a={p.a} b={p.b} />;
}

export default function Page({ params }: { params: Promise<{ a: string; b: string }> }) {
  return (
    <Suspense fallback={<div className="skeleton h-64 rounded-3xl" />}>
      <Inner params={params} />
    </Suspense>
  );
}
