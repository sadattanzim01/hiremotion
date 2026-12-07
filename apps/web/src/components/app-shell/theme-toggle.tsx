"use client";

import { MoonIcon, SunIcon } from "lucide-react";
import { useTheme } from "next-themes";

import { SidebarMenuButton } from "@/components/ui/sidebar";

export function ThemeToggle() {
  const { resolvedTheme, setTheme } = useTheme();

  return (
    <SidebarMenuButton
      tooltip="Toggle theme"
      onClick={() => setTheme(resolvedTheme === "dark" ? "light" : "dark")}
    >
      {/* CSS picks the icon so server and client render the same markup. */}
      <SunIcon className="dark:hidden" />
      <MoonIcon className="hidden dark:block" />
      <span>Toggle theme</span>
    </SidebarMenuButton>
  );
}
