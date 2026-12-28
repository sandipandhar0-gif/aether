"""Safe, reproducible corpus manifest validation and text preparation."""
from __future__ import annotations

import hashlib
import json
import unicodedata
from pathlib import Path
from typing import Any


class CorpusManifestError(ValueError):
    """Raised when a corpus manifest is incomplete or unsafe."""


def prepare_text(text: str, *, collapse_whitespace: bool = True) -> str:
    """Normalize to NFC; optionally collapse whitespace without transliteration."""
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    text = unicodedata.normalize("NFC", text)
    if collapse_whitespace:
        text = " ".join(text.split())
    return text


def validate_manifest(manifest_path: str | Path) -> dict[str, Any]:
    """Validate a JSON manifest and SHA-256 of each referenced local file.

    Expected shape: {"version": 1, "sources": [{"path", "license",
    "origin", "languages", "sha256"}]}. Paths must stay under the manifest
    directory. Corpora are intentionally not bundled with the application.
    """
    path = Path(manifest_path).resolve()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise CorpusManifestError(f"cannot read valid UTF-8 JSON manifest: {exc}") from exc
    if not isinstance(data, dict) or data.get("version") != 1:
        raise CorpusManifestError("manifest must be an object with version: 1")
    sources = data.get("sources")
    if not isinstance(sources, list) or not sources:
        raise CorpusManifestError("manifest sources must be a non-empty list")

    root = path.parent
    seen_hashes: set[str] = set()
    checked = []
    for index, source in enumerate(sources):
        prefix = f"sources[{index}]"
        if not isinstance(source, dict):
            raise CorpusManifestError(f"{prefix} must be an object")
        for field in ("path", "license", "origin", "sha256"):
            if not isinstance(source.get(field), str) or not source[field].strip():
                raise CorpusManifestError(f"{prefix}.{field} is required")
        languages = source.get("languages")
        if not isinstance(languages, list) or not languages or any(
            not isinstance(code, str) or not code.strip() for code in languages
        ):
            raise CorpusManifestError(f"{prefix}.languages must be a non-empty string list")
        candidate = (root / source["path"]).resolve()
        if not candidate.is_relative_to(root):
            raise CorpusManifestError(f"{prefix}.path escapes the manifest directory")
        if not candidate.is_file():
            raise CorpusManifestError(f"{prefix}.path does not exist or is not a file")
        digest = hashlib.sha256(candidate.read_bytes()).hexdigest()
        declared = source["sha256"].lower()
        if len(declared) != 64 or any(c not in "0123456789abcdef" for c in declared):
            raise CorpusManifestError(f"{prefix}.sha256 must be a 64-character hex digest")
        if digest != declared:
            raise CorpusManifestError(f"{prefix}.sha256 does not match file contents")
        if digest in seen_hashes:
            raise CorpusManifestError(f"{prefix} duplicates an earlier source by SHA-256")
        seen_hashes.add(digest)
        checked.append({"path": str(candidate), "sha256": digest, "languages": languages})
    return {"version": 1, "sources_checked": len(checked), "sources": checked}
