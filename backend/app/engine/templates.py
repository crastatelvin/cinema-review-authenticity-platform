"""Indian film PR/template phrase library (plan Appendix A).

Starter set for P1-14; expanded and precision-checked in P1-16.
Matching is case-insensitive substring on normalized text. A phrase
alone never flags a review at high severity — the flag weight combines
with the signal value (plan Appendix A detection rule).
"""

from __future__ import annotations

ENGLISH_PHRASES: tuple[str, ...] = (
    "blockbuster of the year",
    "must watch",
    "goosebumps guaranteed",
    "best film of the decade",
    "career best performance",
    "family entertainer",
    "paisa vasool",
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
    "don't miss it",
    "do not miss it",
    "superb performance",
    "mind blowing",
    "outstanding performance",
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
    "ek number",
)

DEVANAGARI_PHRASES: tuple[str, ...] = (
    "पैसा वसूल",
    "ब्लॉकबस्टर",
    "ज़रूर देखें",
    "मज़ा आ गया",
    "शानदार फिल्म",
    "सुपरहिट",
)

ALL_PHRASES: tuple[str, ...] = ENGLISH_PHRASES + HINGLISH_PHRASES + DEVANAGARI_PHRASES
