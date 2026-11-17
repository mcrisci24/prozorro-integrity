import type { Metadata } from "next";
import { Suspense } from "react";
import { FavouritismView } from "@/components/sections/favouritism-view";

export const metadata: Metadata = { title: "Favouritism" };

export default function Page() {
  return (
    <Suspense fallback={<div className="skeleton h-64 rounded-3xl" />}>
      <FavouritismView />
    </Suspense>
  );
}
