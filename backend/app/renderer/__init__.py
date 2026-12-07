"""Browser renderer tier (P1-28, plan §7.5).

Pluggable page fetching: plain HTTP by default; Playwright when a
permitted page needs JavaScript execution. Rendering is separate from
access rights — a renderer never defeats a bot challenge (see
UPGRADE_PLAN §8.5); sources that challenge automated clients surface
as ``blocked`` coverage instead.
"""
