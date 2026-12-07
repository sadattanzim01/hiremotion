import type { Metadata } from "next";

import { PlaceholderPage } from "@/components/placeholder-page";

export const metadata: Metadata = { title: "Interview" };

export default function InterviewPage() {
  return (
    <PlaceholderPage
      title="Interview Room"
      description="Practice with an AI mock interviewer. Coming in v0.3."
    />
  );
}
