"""Unicode-aware tokenizer baseline for multilingual corpus experiments.

This is intentionally a transparent baseline, not a trained subword tokenizer.
It normalizes canonically equivalent Unicode text to NFC and keeps combining
marks with their base letters across supported writing systems.
"""
from __future__ import annotations

import unicodedata


def _is_word_character(character: str) -> bool:
    """Return whether a code point belongs inside a lexical token."""
    category = unicodedata.category(character)
    return category[0] in {"L", "N", "M"} or character == "_"


def tokenize(text: str) -> list[str]:
    """Split normalized text into words and punctuation/symbol tokens.

    Whitespace is omitted. Letters, numbers, and combining marks remain
    together, which avoids breaking Bengali, Devanagari and other scripts.
    This simple tokenizer does not perform language-specific word segmentation
    for scripts that do not use spaces; that requires a later dedicated stage.
    """
    if not isinstance(text, str):
        raise TypeError("text must be a string")

    normalized = unicodedata.normalize("NFC", text)
    tokens: list[str] = []
    current: list[str] = []

    for character in normalized:
        if _is_word_character(character):
            current.append(character)
            continue
        if current:
            tokens.append("".join(current))
            current.clear()
        if not character.isspace():
            tokens.append(character)

    if current:
        tokens.append("".join(current))
    return tokens


def token_count(text: str) -> int:
    """Return the number of baseline tokens in *text*."""
    return len(tokenize(text))
