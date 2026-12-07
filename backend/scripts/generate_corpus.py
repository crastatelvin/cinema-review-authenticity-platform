"""Generate the synthetic India review corpus (P1-44, plan §15.1).

Deterministic (seed 42): regenerating produces byte-identical output.
2,000 rows across en/hinglish/hi(roman) with known labels:
organic / template_spam / duplicate_campaign / rating_mismatch /
pre_release_burst. Companion traps live in tests/corpus/traps.jsonl
(handwritten edge cases the engine must NOT flag).

Usage: python3 backend/scripts/generate_corpus.py [--output PATH]
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

SEED = 42

ASPECTS = ["screenplay", "background score", "interval sequence", "climax", "cinematography", "editing", "dialogue", "action design"]
POSITIVE_EN = ["was an absolutely great achievement", "kept me hooked and I loved it", "felt like a genuine masterpiece", "was staged with excellent flair", "quietly impressed me, truly amazing work"]
NEGATIVE_EN = ["dragged badly", "felt half-baked", "tested my patience", "never quite worked for me", "was the weakest part"]

ORGANIC_EN = [
    "The {aspect} really {opinion} and the film works best in its quieter stretches",
    "I went in with modest hopes and the {aspect} ended up being the highlight for me",
    "While the {aspect} occasionally repeats itself, the performances hold everything together",
    "A mostly satisfying watch where the {aspect} stands out despite a familiar template",
    "The second half improves once the {aspect} finally finds its rhythm and focus",
]
ORGANIC_HINGLISH = [
    "Movie ka {aspect_en} bahut hi solid hai, interval block to kamaal tha bilkul",
    "Pehla half thoda slow hai lekin climax ka emotional payout sach mein kaam kar gaya",
    "Acting sabki badhiya hai, story thodi predictable hai bas yahi kami lagi",
    "Ek baar dekhne layak hai, gaane aur bgm kaafi achhe lage mujhe personally",
    "Direction mein kuch fresh moments hai, kuch scenes thode lambe lage bas",
]
THEATRES = ["the old single screen near my hostel", "a sleepy weekday morning show", "the new multiplex in town", "a packed Saturday evening crowd", "the quiet theatre near my office"]
DAYS = ["last Friday", "on sunday afternoon", "during the long weekend", "on my day off", "after a very long week"]
TEMPLATE_OPENERS = [
    "Blockbuster of the year! Must watch",
    "Full paisa vasool picture",
    "Best film of the decade",
    "Goosebumps guaranteed",
    "Ek number film hai",
    "Career best performance",
    "Housefull show guaranteed dhamaka",
    "Bhaukaal macha diya theatre mein",
]
TEMPLATE_CLOSERS = [
    "book your tickets now",
    "paisa vasool entertainment",
    "zaroor dekho family ke saath",
    "seetiyan baj gayi hall mein",
    "kya movie hai bhai sahab",
    "full dhamaka experience",
]
MISMATCH_NEGATIVE = [
    "bakwas film hai, ekdum bekar aur boring waste of time bilkul",
    "awful boring waste, worst experience, hated every single minute",
    "faltu faltu faltu, paisa barbaad, complete time waste hai",
    "terrible dragging nonsense, boring from the first scene itself",
]
MISMATCH_POSITIVE = [
    "great amazing excellent masterpiece, loved it completely throughout",
    "zabardast shandar kamaal ki film, mast entertainment packed show",
]


def _organic(rng: random.Random) -> dict:
    # Combinatorial slots (theatre/day) keep accidental exact collisions
    # negligible — duplicates must come from the duplicate_campaign class only.
    suffix = f" — watched it at {rng.choice(THEATRES)} {rng.choice(DAYS)}"
    if rng.random() < 0.55:
        text = rng.choice(ORGANIC_EN).format(
            aspect=rng.choice(ASPECTS),
            opinion=rng.choice(POSITIVE_EN),
            opinion_neg=rng.choice(NEGATIVE_EN),
        ) + suffix
        language = "en"
        rating = rng.choice([6, 7, 7, 8, 8, 9])
    else:
        text = rng.choice(ORGANIC_HINGLISH).replace("{aspect_en}", rng.choice(ASPECTS)) + suffix
        language = "hinglish"
        rating = rng.choice([6, 7, 8, 8, 9])
    return {"text": text, "rating": float(rating), "language": language, "label": "organic"}


def _template(rng: random.Random) -> dict:
    text = f"{rng.choice(TEMPLATE_OPENERS)} — {rng.choice(TEMPLATE_CLOSERS)}, {rng.choice(TEMPLATE_CLOSERS)} guaranteed"
    return {
        "text": text,
        "rating": float(rng.choice([9, 10, 10])),
        "language": "hinglish" if rng.random() < 0.5 else "en",
        "label": "template_spam",
    }


def _mismatch(rng: random.Random) -> dict:
    if rng.random() < 0.5:
        return {"text": rng.choice(MISMATCH_NEGATIVE), "rating": 10.0, "language": "hinglish", "label": "rating_mismatch"}
    return {"text": rng.choice(MISMATCH_POSITIVE), "rating": 1.0, "language": "hinglish", "label": "rating_mismatch"}


def generate(count: int = 2000, seed: int = SEED) -> list[dict]:
    rng = random.Random(seed)
    rows: list[dict] = []
    platforms = ["tmdb", "reddit", "bookmyshow", "imdb", "youtube"]
    weights = [0.3, 0.25, 0.2, 0.15, 0.1]

    def stamp(row: dict, offset_hours: float) -> dict:
        row["platform"] = rng.choices(platforms, weights)[0]
        row["author_id"] = f"user-{rng.randrange(400)}"
        row["posted_offset_hours"] = round(offset_hours, 2)
        return row

    # Organic bulk spread over the week after release. Organic texts are
    # kept unique by construction — accidental collisions would teach the
    # duplicate signal the wrong lesson.
    seen_organic_texts: set[str] = set()

    def unique_organic() -> dict:
        for _attempt in range(50):
            row = _organic(rng)
            if row["text"] not in seen_organic_texts:
                seen_organic_texts.add(row["text"])
                return row
        return row

    n_organic = int(count * 0.50)
    for _ in range(n_organic):
        rows.append(stamp(unique_organic(), rng.uniform(0, 168)))
    # Template spam in the first days.
    for _ in range(int(count * 0.20)):
        rows.append(stamp(_template(rng), rng.uniform(0, 72)))
    # Rating/text mismatch.
    for _ in range(int(count * 0.10)):
        rows.append(stamp(_mismatch(rng), rng.uniform(0, 240)))
    # Duplicate campaigns: same text, many authors.
    n_dup_campaigns = int(count * 0.10) // 4
    for block in range(n_dup_campaigns):
        base = _organic(rng)
        base_text = base["text"] + " #trending"
        for k in range(4):
            row = dict(base)
            row["text"] = base_text
            row["label"] = "duplicate_campaign"
            rows.append(stamp(row, rng.uniform(0, 24)))
    # Pre-release burst: clustered offsets just before/after release.
    remaining = count - len(rows)
    for _ in range(remaining):
        row = unique_organic()
        row["label"] = "pre_release_burst"
        rows.append(stamp(row, rng.uniform(-6, 1)))

    # Title keys for leakage-safe splits (P2-16): campaigns target one
    # film; organic reviews spread across a small filmography.
    titles = [
        "jawan", "animal", "12thfail", "kalki2898ad", "leo", "jailer",
        "pathaan", "dunki", "salaar", "gunturkaaram",
    ]
    campaign_titles = iter(rng.choice(titles) for _ in range(len(rows)))
    current_campaign_title = rng.choice(titles)
    for idx, row in enumerate(rows):
        if row["label"] == "duplicate_campaign" and idx % 4 == 0:
            current_campaign_title = rng.choice(titles)
        row["title_key"] = current_campaign_title if row["label"] == "duplicate_campaign" else rng.choice(titles)

    rng.shuffle(rows)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default=str(Path(__file__).resolve().parents[1] / "tests" / "corpus" / "synthetic_india.jsonl"))
    parser.add_argument("--count", type=int, default=2000)
    args = parser.parse_args()
    rows = generate(args.count)
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"wrote {len(rows)} rows to {out}")


if __name__ == "__main__":
    main()
