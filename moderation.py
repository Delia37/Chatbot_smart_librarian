from __future__ import annotations
import re
import unicodedata
from typing import List, Set, Tuple

# Minimal, extendable list of offensive roots (English + Romanian).
# Keep them lowercase and WITHOUT accents/diacritics.
# Add more as needed for your use case.
_OFFENSIVE_ROOTS: List[str] = [
    # English (non-exhaustive, no slurs)
    "fuck", "shit", "bitch", "asshole", "dick", "bastard", "slut", "whore", "prick",
    "nigga",
]

# Simple leetspeak normalization map (extend if needed)
_LEET_MAP = str.maketrans({
    "0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t",
    "@": "a", "$": "s",
})

def _strip_accents(text: str) -> str:
    return "".join(
        ch for ch in unicodedata.normalize("NFKD", text)
        if not unicodedata.combining(ch)
    )

def _normalize(text: str) -> str:
    text = _strip_accents(text.lower())
    text = text.translate(_LEET_MAP)
    return text

# Build a compiled regex that matches whole-word occurrences of any root.
# We allow simple suffixes (e.g., plural/verb endings) but keep it conservative.
_PATTERNS = [
    re.compile(rf"\b{re.escape(root)}([a-z]+)?\b", re.IGNORECASE)
    for root in _OFFENSIVE_ROOTS
]

def is_offensive(user_text: str) -> Tuple[bool, Set[str]]:
    """
    Returns (flag, matches). 'matches' are the normalized roots that triggered.
    """
    if not user_text:
        return False, set()

    norm = _normalize(user_text)
    hits: Set[str] = set()
    for root, rx in zip(_OFFENSIVE_ROOTS, _PATTERNS):
        if rx.search(norm):
            hits.add(root)
    return (len(hits) > 0), hits
