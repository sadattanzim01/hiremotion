import type { Metadata } from "next";

import { PlaceholderPage } from "@/components/placeholder-page";

export const metadata: Metadata = { title: "Settings" };

export default function SettingsPage() {
  return (
    <PlaceholderPage
      title="Settings"
      description="Statuses, custom fields, AI providers and preferences. Coming with the v0.1 Tracker and v0.2 tasks."
    />
  );
}
