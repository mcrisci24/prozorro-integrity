import type { Metadata } from "next";
import { Suspense } from "react";
import { CompanyView } from "@/components/sections/entity-views";

export const metadata: Metadata = { title: "Company case" };

async function Inner({ params }: { params: Promise<{ code: string }> }) {
  const p = await params;
  return <CompanyView code={p.code} />;
}

export default function Page({ params }: { params: Promise<{ code: string }> }) {
  return (
    <Suspense fallback={<div className="skeleton h-64 rounded-3xl" />}>
      <Inner params={params} />
    </Suspense>
  );
}
