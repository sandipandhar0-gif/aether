"""A small Unicode-aware tokenizer baseline for corpus experiments.

This is deliberately not presented as a trained language model or a production
subword tokenizer. It preserves token surfaces so later training experiments
can compare tokenization strategies without losing Bengali or other scripts.
"""

from __future__ import annotations

import unicodedata


def _is_word_character(character: str) -> bool:
    """Treat letters, numbers and combining marks as parts of a word."""
    category = unicodedata.category(character)
    return category[0] in {"L", "N", "M"} or character == "_"


def tokenize(text: str) -> list[str]:
    """Split text into Unicode words and individual punctuation/symbol tokens.

    Combining marks are kept with their base letters, which is essential for
    Bengali, Devanagari and many other scripts. Whitespace is not emitted.
    """
    if not isinstance(text, str):
        raise TypeError("text must be a string")

    tokens: list[str] = []
    current: list[str] = []
    for character in text:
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
