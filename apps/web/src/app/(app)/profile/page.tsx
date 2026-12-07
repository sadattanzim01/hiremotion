import type { Metadata } from "next";

import { PlaceholderPage } from "@/components/placeholder-page";

export const metadata: Metadata = { title: "Profile" };

export default function ProfilePage() {
  return (
    <PlaceholderPage
      title="Master Profile"
      description="Your experience, projects, education and skills. Coming with the v0.1 Master Profile tasks."
    />
  );
}
