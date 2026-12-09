from __future__ import annotations

import re
from typing import Literal
import unicodedata


_SMART_QUOTES = {
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2013": "-",
    "\u2014": "-",
}

# Fold Devanagari & Telugu short/long vowel signs and virama/halant so minor vowel/conjunct drift compares phonetically.
_INDIC_FOLDS = str.maketrans(
    {
        # Devanagari
        "आ": "अ",
        "ई": "इ",
        "ऊ": "उ",
        "ऐ": "ए",
        "औ": "ओ",
        "ा": "अ",
        "ी": "ि",
        "ू": "ु",
        "ै": "े",
        "ौ": "ो",
        "्": "",
        "ँ": "ं",
        "श": "स",
        "ष": "स",
        # Telugu
        "ఆ": "అ",
        "ఈ": "ఇ",
        "ఊ": "ఉ",
        "ఐ": "ఎ",
        "ఔ": "ఒ",
        "ా": "",
        "ీ": "ి",
        "ూ": "ు",
        "ై": "ె",
        "ౌ": "ొ",
        "్": "",
        "శ": "స",
        "ష": "స",
    }
)


def normalize_token_letters(token: str) -> str:
    """Unicode NFC + casefold keeping only letters, combining marks, and digits."""
    cleaned = token.strip()
    for src, dst in _SMART_QUOTES.items():
        cleaned = cleaned.replace(src, dst)
    cleaned = unicodedata.normalize("NFC", cleaned).casefold()
    return "".join(
        ch for ch in cleaned if unicodedata.category(ch)[0] in ("L", "M", "N")
    )


def levenshtein_distance(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        curr = [i]
        for j, cb in enumerate(b, start=1):
            cost = 0 if ca == cb else 1
            curr.append(min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost))
        prev = curr
    return prev[-1]


def char_similarity(a: str, b: str) -> float:
    if not a and not b:
        return 1.0
    max_len = max(len(a), len(b))
    if max_len == 0:
        return 1.0
    return 1.0 - (levenshtein_distance(a, b) / max_len)


def is_prefix_stutter(expected_norm: str, spoken_raw: str) -> bool:
    """
    Detect ElevenLabs-transcribed syllable stutters such as 'ca-carefully' for 'carefully'
    or 'mon-monsoon' for 'monsoon', while rejecting negative prefixes like 'non-stop'.
    """
    if not expected_norm or not spoken_raw:
        return False
    normed = spoken_raw.strip()
    for src, dst in _SMART_QUOTES.items():
        normed = normed.replace(src, dst)
    if "-" not in normed:
        return False
    parts = [normalize_token_letters(p) for p in normed.split("-")]
    parts = [p for p in parts if p]
    if len(parts) < 2:
        return False
    if parts[-1] != expected_norm:
        return False
    for pref in parts[:-1]:
        if len(pref) >= len(expected_norm) or not expected_norm.startswith(pref):
            return False
    return True


def phonetic_skeleton(word: str) -> str:
    """
    Compute a lightweight script-aware phonetic skeleton for comparing spoken miscues
    against expected words without LLM calls.
    """
    w = normalize_token_letters(word)
    if not w:
        return ""

    # Strip Latin diacritics cleanly via NFD for rough consonant-vowel sound comparison
    # Strip Devanagari Nukta (U+093C) before single-codepoint folding
    w_folded = w.replace("\u093c", "").translate(_INDIC_FOLDS)
    if all(ord(ch) < 0x0370 for ch in w_folded):
        # Pure Latin path
        ascii_w = "".join(
            ch
            for ch in unicodedata.normalize("NFD", w_folded)
            if unicodedata.category(ch) != "Mn"
        )
        # Common English/Romance silent & digraph sound folds
        for pat, rep in (
            (r"^kn", "n"),
            (r"^wr", "r"),
            (r"ph", "f"),
            (r"gh", ""),
            (r"ck", "k"),
            (r"qu", "kw"),
            (r"c(?=[eiy])", "s"),
            (r"c", "k"),
            (r"q", "k"),
            (r"x", "ks"),
            (r"z", "s"),
            (r"v", "f"),
            (r"tion$", "sn"),
            (r"sion$", "sn"),
        ):
            ascii_w = re.sub(pat, rep, ascii_w)

        # Collapse consecutive identical characters & keep initial vowel + consonants
        dedup: list[str] = []
        for idx, ch in enumerate(ascii_w):
            if idx == 0 or ch != ascii_w[idx - 1]:
                if idx == 0 or ch not in "aeiouy":
                    dedup.append(ch)
        return "".join(dedup) or ascii_w[:1]

    # Indic / Unicode path: collapse consecutive duplicates after vowel/halant folds
    out: list[str] = []
    for ch in w_folded:
        if not out or ch != out[-1]:
            out.append(ch)
    return "".join(out)


def phonetic_similarity(expected_norm: str, spoken_norm: str, raw_char_sim: float) -> float:
    """Combined similarity taking the stronger of exact spelling overlap and phonetic skeleton match."""
    skel_a = phonetic_skeleton(expected_norm)
    skel_b = phonetic_skeleton(spoken_norm)
    skel_sim = char_similarity(skel_a, skel_b)
    return round(max(raw_char_sim, skel_sim), 3)


def classify_substitution(
    expected_norm: str, spoken_norm: str, raw_char_sim: float
) -> tuple[Literal["close_sound", "different_word"], float]:
    """Distinguish a close pronunciation attempt ('banyan'->'banana') from a different word ('along'->'across')."""
    p_sim = phonetic_similarity(expected_norm, spoken_norm, raw_char_sim)
    kind: Literal["close_sound", "different_word"] = (
        "close_sound" if p_sim >= 0.58 else "different_word"
    )
    return kind, p_sim
