import type { Metadata } from "next";
import { Suspense } from "react";
import { FavoritismView } from "@/components/sections/favoritism-view";

export const metadata: Metadata = { title: "Favoritism" };

export default function Page() {
  return (
    <Suspense fallback={<div className="skeleton h-64 rounded-3xl" />}>
      <FavoritismView />
    </Suspense>
  );
}
