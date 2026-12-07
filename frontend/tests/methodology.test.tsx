import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import MethodologyPage from "../app/methodology/page";

describe("Methodology page (P2-13)", () => {
  it("renders signals, scoring and limitations", () => {
    render(<MethodologyPage />);
    expect(screen.getByText("Methodology")).toBeInTheDocument();
    expect(screen.getByText(/Version 1.0/)).toBeInTheDocument();
    expect(screen.getByText("S12")).toBeInTheDocument();
    expect(screen.getByText(/insufficient coverage/i)).toBeInTheDocument();
    expect(screen.getByText(/Limitations/)).toBeInTheDocument();
  });
});
