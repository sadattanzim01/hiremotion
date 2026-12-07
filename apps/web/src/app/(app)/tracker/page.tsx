import type { Metadata } from "next";

import { PlaceholderPage } from "@/components/placeholder-page";

export const metadata: Metadata = { title: "Tracker" };

export default function TrackerPage() {
  return (
    <PlaceholderPage
      title="Tracker"
      description="Track job applications on a Kanban board. Coming with the v0.1 Tracker tasks."
    />
  );
}
