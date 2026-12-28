"""A small Unicode-aware tokenizer baseline for corpus experiments.

This is deliberately not presented as a trained language model or a production
subword tokenizer. It preserves token surfaces so later training experiments
can compare tokenization strategies without losing Bengali or other scripts.
"""

from __future__ import annotations

import re

_TOKEN_PATTERN = re.compile(r"\w+|[^\w\s]", flags=re.UNICODE)


def tokenize(text: str) -> list[str]:
    """Split text into Unicode word and punctuation tokens.

    Bengali, Latin, Devanagari and other Unicode letters remain intact.
    Whitespace is intentionally not emitted as a token in this baseline.
    """
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    return _TOKEN_PATTERN.findall(text)


def token_count(text: str) -> int:
    """Return the number of baseline tokens in *text*."""
    return len(tokenize(text))
