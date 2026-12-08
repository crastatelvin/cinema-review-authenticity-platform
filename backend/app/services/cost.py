"""Per-run cost estimation + budget alerts (P4-10).

Cost model (deliberately simple and auditable): scoring cost is
proportional to reviews scored. ``RUN_COST_PER_REVIEW_USD`` is set by the
operator from their actual infra/LLM unit prices; completed runs record
``stats["cost_usd"]`` and runs above ``RUN_COST_ALERT_THRESHOLD_USD``
raise a ``run.cost_alert`` webhook + warning log.
"""

from __future__ import annotations


def estimate_run_cost(n_reviews: int) -> float:
    from app.core.config import settings

    return round(max(0, n_reviews) * settings.run_cost_per_review_usd, 6)


def run_cost_usd(run) -> float:
    """Recorded cost if present, else estimated from stored review count."""
    stats = getattr(run, "stats", None) or {}
    if isinstance(stats.get("cost_usd"), (int, float)):
        return float(stats["cost_usd"])
    reviews = stats.get("reviews")
    if isinstance(reviews, int):
        return estimate_run_cost(reviews)
    persisted = stats.get("persisted") or {}
    if isinstance(persisted, dict):
        for key in ("reviews", "n_reviews"):
            if isinstance(persisted.get(key), int):
                return estimate_run_cost(persisted[key])
    return 0.0


def cost_alert_threshold() -> float:
    from app.core.config import settings

    return float(settings.run_cost_alert_threshold_usd)
