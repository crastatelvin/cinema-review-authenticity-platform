import { render, screen, waitFor } from "@testing-library/react";
import { axe } from "vitest-axe";
import { describe, expect, it } from "vitest";

import AnalysisDashboard from "../components/AnalysisDashboard";

const sampleData = {
  authenticity_score: 72,
  platforms: [
    { platform: "tmdb", score: 80, review_count: 120 },
    { platform: "reddit", score: 64, review_count: 45 },
  ],
};

describe("AnalysisDashboard", () => {
  it("renders the platform chart with bars for each platform (P0-11)", async () => {
    const { container } = render(<AnalysisDashboard data={sampleData} />);
    expect(screen.getByText("Platform Score Chart")).toBeInTheDocument();
    // Recharts animates bars in on mount; wait for the bar paths.
    await waitFor(() => {
      const bars = container.querySelectorAll(".recharts-bar-rectangles path");
      expect(bars.length).toBeGreaterThanOrEqual(2);
    });
  });

  it("renders the empty state when no platform scores exist", () => {
    render(<AnalysisDashboard data={{ authenticity_score: 0, platforms: [] }} />);
    expect(screen.getByText(/No per-platform scores/)).toBeInTheDocument();
  });

  it("has no axe accessibility violations", async () => {
    const { container } = render(<AnalysisDashboard data={sampleData} />);
    const results = await axe(container);
    expect(results).toHaveNoViolations();
  });
});
