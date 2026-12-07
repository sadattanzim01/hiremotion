import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AppSidebar } from "@/components/app-shell/app-sidebar";
import { SidebarProvider } from "@/components/ui/sidebar";
import { TooltipProvider } from "@/components/ui/tooltip";
import { navItems } from "@/config/nav";

const pathname = vi.hoisted(() => ({ value: "/" }));

vi.mock("next/navigation", () => ({
  usePathname: () => pathname.value,
}));

function renderSidebar() {
  return render(
    <TooltipProvider>
      <SidebarProvider>
        <AppSidebar />
      </SidebarProvider>
    </TooltipProvider>,
  );
}

describe("AppSidebar", () => {
  beforeEach(() => {
    pathname.value = "/";
  });

  it("renders a link for every nav item", () => {
    renderSidebar();
    for (const item of navItems) {
      expect(screen.getByRole("link", { name: item.title })).toHaveAttribute(
        "href",
        item.href,
      );
    }
  });

  it("marks only the current section as active", () => {
    pathname.value = "/tracker/123";
    renderSidebar();
    const current = screen.getAllByRole("link", { current: "page" });
    expect(current).toHaveLength(1);
    expect(current[0]).toHaveAccessibleName("Tracker");
  });
});
