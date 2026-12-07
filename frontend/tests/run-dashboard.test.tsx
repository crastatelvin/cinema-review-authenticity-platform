import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import ReviewExplorer from "../components/ReviewExplorer";
import RunDashboard, { type V2Run } from "../components/RunDashboard";
import * as api from "../lib/api";

vi.mock("../lib/api", () => ({
  listReviews: vi.fn(),
  getReview: vi.fn(),
}));

const listReviewsMock = vi.mocked(api.listReviews);
const getReviewMock = vi.mocked(api.getReview);

const sampleRun: V2Run = {
  run_id: 42,
  status: "completed",
  input_type: "name",
  input_value: "Jawan",
  stats: {
    reviews: 800,
    coverage: { status: "partial" },
    aggregation: {
      risk_overall: 63.4,
      band: "elevated",
      ci_low: 58.1,
      ci_high: 68.7,
      status: "ok",
      n_reviews: 800,
      platforms: {
        tmdb: { risk: 41.0, band: "moderate", n: 500, n_scored: 500, coverage: 0.9, status: "scored", ci_low: 38, ci_high: 44 },
        bookmyshow: { risk: 81.0, band: "high", n: 300, n_scored: 290, coverage: 0.8, status: "scored", ci_low: 75, ci_high: 87 },
      },
    },
  },
  stages: [
    { stage: "fetch", source_key: "tmdb", status: "completed", error: null },
    { stage: "fetch", source_key: "bookmyshow", status: "failed", error: "HTTP 403" },
  ],
};

describe("RunDashboard", () => {
  it("shows risk, CI, coverage and platform cards", () => {
    render(<RunDashboard run={sampleRun} />);
    expect(screen.getByText("63")).toBeInTheDocument(); // rounded overall risk
    expect(screen.getByText(/CI 58–69/)).toBeInTheDocument();
    expect(screen.getByText(/coverage: partial/)).toBeInTheDocument();
    expect(screen.getByText("bookmyshow")).toBeInTheDocument();
    expect(screen.getByText(/fetch · bookmyshow — failed/)).toBeInTheDocument();
  });

  it("shows insufficient coverage message without a point estimate", () => {
    const run: V2Run = {
      ...sampleRun,
      stats: {
        reviews: 3,
        aggregation: {
          risk_overall: null,
          band: null,
          ci_low: null,
          ci_high: null,
          status: "insufficient_coverage",
          n_reviews: 3,
          platforms: {},
        },
      },
    };
    render(<RunDashboard run={run} />);
    expect(screen.getByText(/Insufficient coverage/)).toBeInTheDocument();
  });
});

describe("ReviewExplorer", () => {
  beforeEach(() => {
    vi.resetAllMocks();
  });

  it("lists reviews and loads evidence detail on click", async () => {
    listReviewsMock.mockResolvedValue({
      items: [
        {
          review_id: 7,
          platform: "bookmyshow",
          language: "hinglish",
          rating: 10,
          risk: 87,
          band: "high",
          reasons: [{ code: "template_phrase", label: "PR template reuse" }],
        },
      ],
      next_cursor: null,
      has_more: false,
      total_estimate: 1,
    });
    getReviewMock.mockResolvedValue({
      review_id: 7,
      text: "blockbuster of the year must watch full paisa vasool experience",
      rating: 10,
      risk: 87,
      band: "high",
      signals: [
        { signal: "S1", value: 0.9, confidence: 0.5 },
        { signal: "S3", value: 1.0, confidence: 0.9 },
      ],
      reasons: [{ code: "template_phrase", label: "PR template reuse", evidence: { phrases: [] } }],
    });

    render(<ReviewExplorer runId={42} />);
    const row = await screen.findByRole("button", { name: /bookmyshow.*high/ });
    fireEvent.click(row);
    await waitFor(() => expect(screen.getByText(/blockbuster of the year/)).toBeInTheDocument());
    expect(screen.getByText(/S3: 1\.00/)).toBeInTheDocument();
    expect(screen.getByText("PR template reuse")).toBeInTheDocument();
  });
});
