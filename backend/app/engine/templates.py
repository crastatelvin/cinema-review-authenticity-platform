"""Indian film PR/template phrase library (plan Appendix A, P1-16).

70 curated phrases across English, Hinglish (Roman Hindi) and
Devanagari. Matching is case-insensitive substring on normalized
text; ``ALL_PHRASES`` is deduplicated (a phrase listed under two
languages must still count once).

Detection rule (plan Appendix A): a phrase contributes only inside the
signal combination — S3 value needs corroborating rarity/context at
aggregation time, and a single-phrase match yields 0.5, never a
high-severity flag alone (see engine/signals.py).
"""

from __future__ import annotations

ENGLISH_PHRASES: tuple[str, ...] = (
    "blockbuster of the year",
    "must watch",
    "goosebumps guaranteed",
    "best film of the decade",
    "career best performance",
    "family entertainer",
    "no words",
    "screenplay is tight",
    "bgm is terrific",
    "book your tickets now",
    "first day first show",
    "housefull show",
    "mass entertainer",
    "watch it for the star",
    "oscar worthy",
    "once in a lifetime",
    "do not miss it",
    "superb performance",
    "mind blowing",
    "outstanding performance",
    "best movie ever",
    "movie of the year",
    "won't regret",
    "worth every rupee",
    "worth every penny",
    "stop reading reviews",
    "just go for it",
    "interval block is",
    "second half is",
    "visual spectacle",
    "technical brilliance",
    "power packed performance",
    "stellar performance",
    "crowd erupted",
)

HINGLISH_PHRASES: tuple[str, ...] = (
    "paisa vasool",
    "maza aa gaya",
    "ekdum mast",
    "full paisa vasool",
    "blockbuster hai",
    "zaroor dekho",
    "family ke saath dekho",
    "picture superhit hai",
    "dhamaka",
    "bhaukaal",
    "kya movie hai",
    "ek number film",
    "gajab ki film",
    "kamaal ki film",
    "badiya movie hai",
    "super duper hit",
    "interval tak mast hai",
    "climax to kamaal hai",
    "hero ka entry",
    "seetiyan baj gayi",
    "taaliyan ruki nahi",
    "ab tak ki best",
    "sabse best film",
    "ekdum jhakaas",
)

DEVANAGARI_PHRASES: tuple[str, ...] = (
    "पैसा वसूल",
    "ब्लॉकबस्टर",
    "ज़रूर देखें",
    "मज़ा आ गया",
    "शानदार फिल्म",
    "सुपरहिट",
    "शानदार प्रदर्शन",
    "पैसा वसूल फिल्म",
    "ब्लॉकबस्टर फिल्म",
    "एक नंबर फिल्म",
    "गजब की फिल्म",
    "परिवार के साथ देखें",
)

ALL_PHRASES: tuple[str, ...] = tuple(
    dict.fromkeys(ENGLISH_PHRASES + HINGLISH_PHRASES + DEVANAGARI_PHRASES)
)
