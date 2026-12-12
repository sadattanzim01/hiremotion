import type { Metadata } from "next";

import { ProfileEditor } from "@/components/profile/profile-editor";

export const metadata: Metadata = { title: "Profile" };

export default function ProfilePage() {
  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-6 p-4 md:p-8">
      <div>
        <h2 className="text-2xl font-semibold">Master Profile</h2>
        <p className="text-muted-foreground">
          Your experience, projects, education and skills, entered once.
        </p>
      </div>
      <ProfileEditor />
    </div>
  );
}
