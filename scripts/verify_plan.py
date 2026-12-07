#!/usr/bin/env python3
"""Verify the plan documents are internally consistent and executable.

Checks:
  1. Section numbering is contiguous at the top level.
  2. Task IDs are unique and gap-free per phase.
  3. Every task ID has exactly one checkbox (open or done).
  4. Section cross-references (§x.y) resolve, including cross-document refs.
  5. Task references (P1-07) resolve to a real task.
  6. Relative Markdown links resolve.
  7. Brand assets referenced in tables exist on disk.
  8. Files marked as existing (not "new/planned") exist.

Usage: python3 scripts/verify_plan.py [--json]
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLAN = ROOT / "docs" / "IMPLEMENTATION_PLAN.md"
UPGRADE = ROOT / "docs" / "UPGRADE_PLAN.md"

# Paths the plan explicitly introduces; absence today is expected.
PLANNED = {
    "backend/app/collectors/",
    "backend/app/engine/",
    "backend/app/renderer/",
    "backend/tests/",
    "backend/tests/corpus/",
    "backend/tests/corpus/traps/",
    "backend/tests/fixtures/",
    "backend/tests/fixtures/api/",
    "backend/tests/fixtures/titles/",
    "docs/methodology.md",
    "docs/model-cards/",
    "docs/partners/",
    "docs/adr/",
    "docs/runbooks/",
    "frontend/app/app/",
    "frontend/tests/",
}

# Topics a buildable plan must address. Each entry is a group of
# alternative spellings; at least one must appear.
REQUIRED_TOPICS = {
    "timezone/release calendar": ["Asia/Kolkata", "title_releases"],
    "baseline cold start": ["hierarchical shrinkage", "cold start", "baseline bootstrap"],
    "statistical validity": ["cluster bootstrap", "multiple comparisons", "Benjamini"],
    "job semantics": ["dead-letter", "visibility timeout", "backpressure"],
    "api error contract": ["problem+json", "RFC 9457"],
    "idempotency": ["Idempotency-Key"],
    "webhooks": ["X-Cineverity-Signature", "webhook"],
    "tenancy isolation": ["row-level security", "RLS"],
    "threat model": ["SSRF", "prompt injection"],
    "publication policy": ["right of reply", "corrections"],
    "slo": ["RPO", "RTO"],
    "test fixtures": ["fixtures", "synthetic"],
    "drift": ["PSI", "drift"],
    "model governance": ["model card", "approved_by"],
    "access/partnership": ["access-matrix", "partner"],
    "coverage states": ["not_authorized", "blocked"],
    "retention": ["retention"],
    "cost": ["cost"],
    "out of scope": ["out of scope"],
    "success metrics": ["Success criteria"],
    "migration/rename": ["Naming reconciliation", "rename"],
    "review lifecycle": ["identity_key", "is_deleted"],
}


def headings(text: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for line in text.splitlines():
        m = re.match(r"^## (\d+)\.", line)
        if m:
            found[m.group(1)] = line
        m = re.match(r"^### (\d+\.\d+)", line)
        if m:
            found[m.group(1)] = line
    return found


def check_ids(text: str) -> tuple[list[str], dict[str, list[int]], list[str]]:
    ids = re.findall(r"\*\*(P[0-4]-\d{2})\*\*", text)
    dups = sorted({x for x in ids if ids.count(x) > 1})
    by_phase: dict[str, list[int]] = {}
    for x in ids:
        phase, num = x.split("-")
        by_phase.setdefault(phase, []).append(int(num))
    gaps: list[str] = []
    for phase, nums in by_phase.items():
        expected = set(range(1, max(nums) + 1))
        for missing in sorted(expected - set(nums)):
            gaps.append(f"{phase}-{missing:02d}")
    return ids, by_phase, dups + gaps


def check_checkboxes(text: str, ids: list[str]) -> list[str]:
    problems: list[str] = []
    for task in ids:
        open_box = re.search(rf"- \[ \] \*\*{task}\*\*", text)
        done_box = re.search(rf"- \[x\] \*\*{task}\*\*", text)
        if bool(open_box) == bool(done_box):
            problems.append(f"{task}: expected exactly one checkbox, found open={bool(open_box)} done={bool(done_box)}")
    return problems


def check_done_counts(text: str) -> list[str]:
    """The §22 verification record quotes done/open counts; they must
    match the actual checkboxes or the record is lying (P0-17)."""
    problems: list[str] = []
    done = len(re.findall(r"- \[x\] \*\*P[0-4]-\d{2}\*\*", text))
    open_ = len(re.findall(r"- \[ \] \*\*P[0-4]-\d{2}\*\*", text))
    m = re.search(r"\((\d+) done, (\d+) open\)", text)
    if not m:
        return ["§22 done/open count not found"]
    claimed_done, claimed_open = int(m.group(1)), int(m.group(2))
    if (claimed_done, claimed_open) != (done, open_):
        problems.append(
            f"§22 claims ({claimed_done} done, {claimed_open} open) but checkboxes show ({done} done, {open_} open)"
        )
    return problems


def check_refs(text: str, own: dict[str, str], other: dict[str, str], other_name: str) -> list[str]:
    missing: list[str] = []
    for line in text.splitlines():
        for ref in re.findall(r"§(\d+(?:\.\d+)?)", line):
            if ref in own:
                continue
            if other_name in line and ref in other:
                continue
            missing.append(ref)
    return sorted(set(missing))


def check_links(text: str, base: Path) -> list[str]:
    broken: list[str] = []
    for link in re.findall(r"\]\(([^)]+)\)", text):
        if link.startswith(("http://", "https://", "#", "mailto:")):
            continue
        target = link.split("#")[0]
        if not target:
            continue
        if not (base / target).exists() and not (ROOT / target).exists():
            broken.append(link)
    return broken


def check_assets(text: str) -> list[str]:
    missing: list[str] = []
    for asset in re.findall(r"`(frontend/(?:public/brand|app)/[^`]+\.(?:png|svg|jpg|jpeg|webp))`", text):
        if not (ROOT / asset).exists():
            missing.append(asset)
    return missing


def check_paths(text: str) -> list[str]:
    missing: list[str] = []
    for raw in re.findall(r"`((?:backend|frontend|docs|\.github)/[^`]+)`", text):
        candidate = raw.split(" ")[0].rstrip(".,;)")
        if any(token in candidate for token in ("{", "*", "…", "<", ">", ":")):
            continue
        if candidate in PLANNED or candidate.rstrip("/") in {p.rstrip("/") for p in PLANNED}:
            continue
        if not (ROOT / candidate).exists():
            missing.append(candidate)
    return sorted(set(missing))


def check_tasks_have_accept(text: str) -> list[str]:
    """Every checklist task line must carry an explicit Accept: clause."""
    problems: list[str] = []
    for line in text.splitlines():
        m = re.match(r"- \[[ x~]\] \*\*(P[0-4]-\d{2})\*\*", line)
        if m and "Accept:" not in line:
            problems.append(f"{m.group(1)}: missing Accept: clause")
    return problems


def check_topics(text: str) -> list[str]:
    lowered = text.lower()
    missing: list[str] = []
    for topic, alternatives in REQUIRED_TOPICS.items():
        if not any(alt.lower() in lowered for alt in alternatives):
            missing.append(topic)
    return missing


def check_phase_sections(text: str) -> list[str]:
    problems: list[str] = []
    for phase in ("P0", "P1", "P2", "P3", "P4"):
        if f"### {phase} —" not in text and f"### {phase} -" not in text:
            problems.append(f"missing checklist section for {phase}")
    return problems


def check_table_shape(text: str) -> list[str]:
    """Every Markdown table must have a consistent column count."""
    problems: list[str] = []
    block: list[tuple[int, str]] = []
    start = 0
    for i, line in enumerate(text.splitlines() + [""], start=1):
        if line.startswith("|"):
            if not block:
                start = i
            block.append((i, line))
        else:
            if len(block) >= 2:
                # Escaped pipes (\|) are cell content, not delimiters.
                counts = {len(row.replace("\\|", "").split("|")) for _, row in block}
                if len(counts) > 1:
                    problems.append(f"table at line {start}: inconsistent columns {sorted(counts)}")
            block = []
    return problems


def check_section_order(plan_heads: dict[str, str]) -> list[int]:
    numbers = sorted(int(k) for k in plan_heads if "." not in k)
    expected = list(range(numbers[0], numbers[-1] + 1))
    return [n for n in expected if n not in numbers]


def main() -> int:
    plan = PLAN.read_text()
    upgrade = UPGRADE.read_text()
    plan_heads = headings(plan)
    upgrade_heads = headings(upgrade)

    ids, by_phase, id_problems = check_ids(plan)
    report = {
        "implementation_plan": {
            "lines": len(plan.splitlines()),
            "top_level_sections": len([h for h in plan_heads if "." not in h]),
            "subsections": len([h for h in plan_heads if "." in h]),
            "tasks": len(ids),
            "tasks_by_phase": {k: len(v) for k, v in sorted(by_phase.items())},
            "missing_section_numbers": check_section_order(plan_heads),
            "checkbox_problems": check_checkboxes(plan, ids),
            "tasks_without_accept": check_tasks_have_accept(plan),
            "done_count_problems": check_done_counts(plan),
            "missing_topics": check_topics(plan),
            "missing_phase_sections": check_phase_sections(plan),
            "malformed_tables": check_table_shape(plan),
            "id_problems": id_problems,
            "missing_section_refs": check_refs(plan, plan_heads, upgrade_heads, "UPGRADE_PLAN.md"),
            "broken_links": check_links(plan, PLAN.parent),
            "missing_assets": check_assets(plan),
            "missing_existing_paths": check_paths(plan),
        },
        "upgrade_plan": {
            "lines": len(upgrade.splitlines()),
            "missing_section_refs": check_refs(upgrade, upgrade_heads, plan_heads, "IMPLEMENTATION_PLAN.md"),
            "broken_links": check_links(upgrade, UPGRADE.parent),
        },
    }

    failures = []
    for doc, data in report.items():
        for key, value in data.items():
            if isinstance(value, list) and key not in ("tasks_by_phase",) and value:
                failures.append(f"{doc}.{key}: {value}")

    report["ok"] = not failures

    if "--json" in sys.argv:
        print(json.dumps(report, indent=2))
    else:
        print(f"Implementation plan : {report['implementation_plan']['lines']} lines, "
              f"{report['implementation_plan']['tasks']} tasks "
              f"{report['implementation_plan']['tasks_by_phase']}")
        print(f"Upgrade plan        : {report['upgrade_plan']['lines']} lines")
        if failures:
            print("FAIL")
            for failure in failures:
                print(" -", failure)
        else:
            print("PASS — numbering, task IDs, checkboxes, references, links, assets, paths")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
