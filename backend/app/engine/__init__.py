"""Signal engine (plan §9): pure per-review signal computation.

Kept dependency-light and deterministic: no DB, no network. The
executor persists whatever this package returns.
"""
