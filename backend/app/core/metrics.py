"""Prometheus metrics beyond the HTTP instrumentator defaults (P4-03)."""

from __future__ import annotations

from prometheus_client import Counter, Gauge

RUN_TERMINAL = Counter(
    "cineverity_run_terminal_total",
    "Analysis runs reaching a terminal state, by outcome",
    ["outcome"],  # completed | failed
)

# Pre-initialise label values so series exist (zeros) before the first run.
RUN_TERMINAL.labels(outcome="completed")
RUN_TERMINAL.labels(outcome="failed")

RUN_REVIEWS = Gauge(
    "cineverity_run_reviews",
    "Reviews scored in the most recently completed run",
)


def record_run_terminal(outcome: str, reviews: int | None = None) -> None:
    RUN_TERMINAL.labels(outcome=outcome).inc()
    if reviews is not None:
        RUN_REVIEWS.set(reviews)
