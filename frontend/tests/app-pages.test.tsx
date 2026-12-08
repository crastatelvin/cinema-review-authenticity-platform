import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import DashboardPage from "../app/app/page";
import ComparePage from "../app/app/compare/page";
import LoginPage from "../app/login/page";
import CandidatePicker from "../components/CandidatePicker";
import * as api from "../lib/api";
import { LanguageProvider } from "../lib/i18n";

vi.mock("../lib/api", () => ({
  listRuns: vi.fn(),
  compareRuns: vi.fn(),
  requestMagicLink: vi.fn(),
  verifyMagicLink: vi.fn(),
  createRun: vi.fn(),
  planTitle: vi.fn(),
  getMe: vi.fn(),
  listOrgs: vi.fn(),
  listApiKeys: vi.fn(),
  createApiKey: vi.fn(),
  revokeApiKey: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

function wrap(ui: React.ReactNode) {
  return <LanguageProvider>{ui}</LanguageProvider>;
}

describe("P3-04 dashboard", () => {
  beforeEach(() => vi.resetAllMocks());

  it("lists runs with risk and band", async () => {
    vi.mocked(api.listRuns).mockResolvedValue({
      runs: [
        {
          run_id: 7,
          status: "completed",
          input_type: "url",
          input_value: "https://example.com/jawan",
          risk_overall: 42.5,
          band: "moderate",
          coverage_status: "ok",
          created_at: "2026-12-08T00:00:00Z",
        },
      ],
      total: 1,
      limit: 20,
      offset: 0,
    });
    render(wrap(<DashboardPage />));
    expect(await screen.findByText(/example\.com\/jawan/)).toBeInTheDocument();
    expect(screen.getByText("moderate")).toBeInTheDocument();
  });

  it("shows empty state", async () => {
    vi.mocked(api.listRuns).mockResolvedValue({ runs: [], total: 0, limit: 20, offset: 0 });
    render(wrap(<DashboardPage />));
    expect(await screen.findByText(/No runs yet/)).toBeInTheDocument();
  });
});

describe("P3-05 compare", () => {
  beforeEach(() => vi.resetAllMocks());

  it("renders CI and delta vs first", async () => {
    vi.mocked(api.compareRuns).mockResolvedValue({
      comparisons: [
        { run_id: 1, status: "completed", input_value: "Jawan", risk_overall: 40, band: "moderate", ci_low: 35, ci_high: 45, coverage_status: "ok", delta_vs_first: 0, platforms: { tmdb: 40 } },
        { run_id: 2, status: "completed", input_value: "Animal", risk_overall: 65, band: "elevated", ci_low: 60, ci_high: 70, coverage_status: "ok", delta_vs_first: 25, platforms: { tmdb: 65 } },
      ],
    });
    render(wrap(<ComparePage />));
    fireEvent.change(screen.getByLabelText(/Run IDs/i), { target: { value: "1, 2" } });
    fireEvent.click(screen.getByRole("button", { name: /Load comparison/i }));
    expect(await screen.findByText(/35–45/)).toBeInTheDocument();
    expect(screen.getByText("+25")).toBeInTheDocument();
  });
});

describe("CandidatePicker + login (P3-04/P3-12)", () => {
  it("renders candidates", () => {
    const onPick = vi.fn();
    render(wrap(
      <CandidatePicker
        candidates={[{ tmdb_id: 1, imdb_id: null, name: "Jawan", original_name: null, year: 2023, release_date: null, original_language: "hi", poster_url: null, popularity: 1, confidence: 0.9 }]}
        onPick={onPick}
      />,
    ));
    fireEvent.click(screen.getByRole("button", { name: /Jawan/ }));
    expect(onPick).toHaveBeenCalled();
  });

  it("shows dev token after magic-link request", async () => {
    vi.mocked(api.requestMagicLink).mockResolvedValue({ sent: true, dev_token: "tok-123" });
    render(wrap(<LoginPage />));
    fireEvent.change(screen.getByLabelText(/Email address/i), { target: { value: "a@example.com" } });
    fireEvent.click(screen.getByRole("button", { name: /Send magic link/i }));
    await waitFor(() => expect(screen.getByLabelText(/Sign-in token/i)).toHaveValue("tok-123"));
  });
});
