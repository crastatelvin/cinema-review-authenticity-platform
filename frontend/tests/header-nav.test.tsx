import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import HeaderNav from "../components/HeaderNav";
import { LanguageProvider } from "../lib/i18n";

vi.mock("next/navigation", () => ({
  usePathname: () => "/app/settings",
  useRouter: () => ({ push: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

describe("HeaderNav", () => {
  it("links to Settings in the primary navigation", () => {
    render(
      <LanguageProvider>
        <HeaderNav />
      </LanguageProvider>,
    );
    const settings = screen.getByRole("link", { name: "Settings" });
    expect(settings).toHaveAttribute("href", "/app/settings");
    expect(settings).toHaveClass("nav-active");
  });

  it("⌘K chip is a working button that opens the command palette", () => {
    render(
      <LanguageProvider>
        <HeaderNav />
      </LanguageProvider>,
    );
    const onOpen = vi.fn();
    window.addEventListener("cineverity:open-command-palette", onOpen);
    fireEvent.click(screen.getByRole("button", { name: "Open command palette" }));
    expect(onOpen).toHaveBeenCalledTimes(1);
    window.removeEventListener("cineverity:open-command-palette", onOpen);
  });
});
