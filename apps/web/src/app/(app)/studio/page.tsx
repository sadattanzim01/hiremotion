import type { Metadata } from "next";

import { PlaceholderPage } from "@/components/placeholder-page";

export const metadata: Metadata = { title: "Studio" };

export default function StudioPage() {
  return (
    <PlaceholderPage
      title="Resume Studio"
      description="Build resumes from your profile with LaTeX templates. Coming with the v0.1 Resume Studio tasks."
    />
  );
}
