"""Language-aware sentiment stub for S5 (P1-18, interim until P2-05).

English delegates to the existing lexicon scorer. Hinglish uses a
Roman-Hindi lexicon, Hindi/Marathi a Devanagari lexicon; emoji add a
small capped adjustment in every language. Other Indic languages fall
back to the English lexicon (usually ~0, hence low-confidence
mismatch) until the multilingual ABSA model lands.
"""

from __future__ import annotations

import re

from app.ml.sentiment import sentiment_score as _english_sentiment

_HINGLISH_POSITIVE = {
    "mast", "zabardast", "shandar", "badhiya", "accha", "achhe", "kamaal",
    "dhamaal", "bhaukaal", "ekdum", "best", "superhit", "blockbuster",
}
_HINGLISH_NEGATIVE = {
    "bakwas", "bakwaas", "bekar", "faltu", "wahiyat", "ghatiya",
    "barbaad", "boring", "waste", "kharaab", "ganda",
}
_DEVANAGARI_POSITIVE = {"शानदार", "अच्छा", "बेहतरीन", "मज़ेदार", "लाजवाब", "दमदार"}
_DEVANAGARI_NEGATIVE = {"बकवास", "बेकार", "घटिया", "बोरिंग", "खराब", "फालतू"}

_POSITIVE_EMOJI = ("😍", "🔥", "👏", "❤️", "😎", "👍")
_NEGATIVE_EMOJI = ("😡", "👎", "🤮", "😤", "💩")


def _lexicon_score(tokens: set[str], positive: set[str], negative: set[str]) -> float:
    score = len(tokens & positive) - len(tokens & negative)
    return max(-1.0, min(1.0, score / 2))


def sentiment_v1(text: str, language: str | None, predictor=None) -> tuple[float, str]:
    """Return (sentiment in [-1, 1], source_name).

    A trained predictor (P2-05) wins when supplied; lexicons are the
    fallback so S5 never hard-fails without an artifact.
    """
    if predictor is not None:
        return float(predictor(text)), getattr(predictor, "model_label", "model")
    lang = (language or "en").lower()
    if lang == "en":
        score, name = _english_sentiment(text), "en-lexicon"
    elif lang == "hinglish":
        tokens = set(re.findall(r"[a-z']+", text.lower()))
        score, name = _lexicon_score(tokens, _HINGLISH_POSITIVE, _HINGLISH_NEGATIVE), "hinglish-lexicon"
    elif lang in {"hi", "mr"}:
        tokens = set(text.split())
        score = _lexicon_score(tokens, _DEVANAGARI_POSITIVE, _DEVANAGARI_NEGATIVE)
        name = "devanagari-lexicon"
    else:
        score, name = _english_sentiment(text), "en-fallback"

    score += 0.25 * min(2, sum(text.count(e) for e in _POSITIVE_EMOJI))
    score -= 0.25 * min(2, sum(text.count(e) for e in _NEGATIVE_EMOJI))
    return max(-1.0, min(1.0, score)), name
