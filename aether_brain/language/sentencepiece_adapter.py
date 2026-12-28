"""Optional SentencePiece adapter; importing this module needs no model download."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .corpus import prepare_text


class TokenizerArtifactError(RuntimeError):
    """Raised when an optional SentencePiece artifact cannot be loaded."""


class SentencePieceTokenizer:
    def __init__(self, model_path: str | Path):
        path = Path(model_path)
        if not path.is_file():
            raise TokenizerArtifactError(f"tokenizer model not found: {path}")
        try:
            import sentencepiece as spm
        except ImportError as exc:
            raise TokenizerArtifactError(
                "SentencePiece is optional; install requirements-tokenizer.txt"
            ) from exc
        self._processor: Any = spm.SentencePieceProcessor()
        if not self._processor.load(str(path)):
            raise TokenizerArtifactError(f"could not load tokenizer model: {path}")
        self.model_path = path

    def encode(self, text: str) -> list[int]:
        return list(self._processor.encode(prepare_text(text), out_type=int))

    def decode(self, ids: list[int]) -> str:
        if not isinstance(ids, list) or any(type(item) is not int for item in ids):
            raise TypeError("ids must be a list of integers")
        return self._processor.decode(ids)

    def encode_pieces(self, text: str) -> list[str]:
        return list(self._processor.encode(prepare_text(text), out_type=str))
