"""Prepare validated, licensed corpus files into a normalized training text file."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from aether_brain.language.corpus import (
    CorpusManifestError, prepare_text, validate_manifest,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        manifest = validate_manifest(args.manifest)
        chunks = []
        for source in manifest["sources"]:
            raw = Path(source["path"]).read_text(encoding="utf-8")
            for line in raw.splitlines():
                normalized = prepare_text(line)
                if normalized:
                    chunks.append(normalized)
    except (CorpusManifestError, OSError, UnicodeError) as exc:
        parser.error(str(exc))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("\n".join(chunks) + "\n", encoding="utf-8")
    print(f"Prepared {len(chunks)} source documents into {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
