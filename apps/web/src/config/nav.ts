import type { LucideIcon } from "lucide-react";
import {
  BriefcaseIcon,
  FileTextIcon,
  MessageSquareIcon,
  SettingsIcon,
  UserIcon,
} from "lucide-react";

export type NavItem = {
  title: string;
  href: string;
  icon: LucideIcon;
};

// Sidebar sections. Add an entry here to add a section.
export const navItems: NavItem[] = [
  { title: "Profile", href: "/profile", icon: UserIcon },
  { title: "Studio", href: "/studio", icon: FileTextIcon },
  { title: "Tracker", href: "/tracker", icon: BriefcaseIcon },
  { title: "Interview", href: "/interview", icon: MessageSquareIcon },
  { title: "Settings", href: "/settings", icon: SettingsIcon },
];

export function isActive(href: string, pathname: string): boolean {
  return pathname === href || pathname.startsWith(`${href}/`);
}

export function findNavItem(pathname: string): NavItem | undefined {
  return navItems.find((item) => isActive(item.href, pathname));
}
