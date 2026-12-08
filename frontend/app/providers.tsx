"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { Theme } from "@astryxdesign/core/theme";
import { LinkProvider } from "@astryxdesign/core/Link";
import { gothicTheme } from "@astryxdesign/theme-gothic/built";
import { LanguageProvider } from "../lib/i18n";

// Astryx theme root (Meta design system): Gothic dark-only theme with
// Next.js Link integration. See docs/design-system.md.
export default function Providers({ children }: { children: ReactNode }) {
  return (
    <Theme theme={gothicTheme} mode="dark">
      <LinkProvider component={Link}>
        <LanguageProvider>{children}</LanguageProvider>
      </LinkProvider>
    </Theme>
  );
}
