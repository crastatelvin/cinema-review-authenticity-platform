"""P2-17: licence register covers every dataset the project touches."""

from pathlib import Path

REGISTER = Path(__file__).resolve().parents[2] / "docs" / "ml-licences.md"

DATASETS = [
    "Synthetic India corpus",
    "TMDB movie/review API data",
    "Reddit API data",
    "YouTube Data API comments",
    "IMDb non-commercial datasets",
    "IMDb review research corpus",
    "YelpCHI",
    "BookMyShow reviews",
    "Human annotations",
]


def test_register_lists_every_dataset_with_basis():
    text = REGISTER.read_text(encoding="utf-8")
    for name in DATASETS:
        assert name in text, f"missing register row: {name}"
    # Every row carries a licence/terms column entry and a use basis.
    table_lines = [line for line in text.splitlines() if line.startswith("|") and "---" not in line]
    header, rows = table_lines[0], table_lines[1:]
    assert "Licence" in header and "Use basis" in header
    assert len(rows) >= len(DATASETS)
    for row in rows:
        cells = [c.strip() for c in row.split("|")[1:-1]]
        assert all(cells), f"empty cell in register row: {row[:80]}"
