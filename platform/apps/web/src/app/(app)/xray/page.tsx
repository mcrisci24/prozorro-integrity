import type { Metadata } from "next";
import { QueueView } from "@/components/xray/queue-view";

export const metadata: Metadata = { title: "Tender X-ray" };

export default function Page() {
  return <QueueView />;
}
