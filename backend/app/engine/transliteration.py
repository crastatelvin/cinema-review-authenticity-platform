"""Roman <-> Devanagari canonicalization for cross-script duplicates (P1-43).

The same review copied across scripts (Roman Hinglish on one platform,
Devanagari on another) defeats exact matching. We fold both scripts
onto a canonical Roman token form via a curated word map covering the
common film-review vocabulary. Unknown words pass through unchanged,
so partial matches still work on the mapped vocabulary.

This is deliberately *not* a general transliterator — it is a
duplicate-detection canonicalizer with a bounded, auditable word list.
IndicTrans-scale transliteration remains a P2 option behind the same
interface.
"""

from __future__ import annotations

import re

# roman canonical -> devanagari variants
_WORD_PAIRS: dict[str, tuple[str, ...]] = {
    "paisa": ("पैसा",),
    "vasool": ("वसूल",),
    "film": ("फिल्म",),
    "movie": ("मूवी", "मूवि"),
    "mast": ("मस्त",),
    "bakwas": ("बकवास",),
    "bekar": ("बेकार", "बेक़ार"),
    "zabardast": ("ज़बरदस्त", "जबरदस्त"),
    "shandar": ("शानदार",),
    "dhamaal": ("धमाल",),
    "kamaal": ("कमाल",),
    "maza": ("मज़ा", "मजा"),
    "blockbuster": ("ब्लॉकबस्टर",),
    "superhit": ("सुपरहिट",),
    "best": ("बेस्ट",),
    "ekdum": ("एकदम",),
    "full": ("फुल",),
    "interval": ("इंटरवल", "इन्टरवल"),
    "block": ("ब्लॉक",),
    "picture": ("पिक्चर",),
    "hai": ("है",),
    "nahi": ("नहीं", "नही"),
    "tha": ("था",),
    "thi": ("थी",),
    "accha": ("अच्छा",),
    "gajab": ("गजब", "ग़ज़ब"),
    "bahut": ("बहुत",),
    "bohot": ("बहुत",),
    "yaar": ("यार",),
    "badiya": ("बढ़िया", "बढिया"),
    "faltu": ("फालतू",),
    "wahiyat": ("वाहियात",),
    "ghatiya": ("घटिया",),
    "boring": ("बोरिंग",),
    "scene": ("सीन",),
    "hero": ("हीरो",),
    "story": ("कहानी",),
    "climax": ("क्लाइमैक्स", "क्लाइमेक्स"),
}

_DEVA_TO_ROMAN: dict[str, str] = {}
for _roman, _devas in _WORD_PAIRS.items():
    for _deva in _devas:
        _DEVA_TO_ROMAN[_deva] = _roman

# Tokenize by script class: Devanagari combining marks (matras, virama)
# are not matched by \w, so a single \w+ would shred Hindi words.
_TOKEN_RE = re.compile(r"[0-9A-Za-z']+|[\u0900-\u097F]+")


def canonical_form(text: str) -> str:
    """Fold text to canonical Roman tokens for duplicate comparison."""
    tokens = _TOKEN_RE.findall(text.lower())
    return " ".join(_DEVA_TO_ROMAN.get(token, token) for token in tokens)
