"""Report transparent tokenizer metrics for UTF-8 multilingual evaluation lines."""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from aether_brain.language.corpus import prepare_text
from aether_brain.language.sentencepiece_adapter import SentencePieceTokenizer


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument("--input", required=True, type=Path,
                        help="UTF-8 JSONL with one {language, text} object per line")
    args = parser.parse_args()
    tokenizer = SentencePieceTokenizer(args.model)
    totals = defaultdict(lambda: {"examples": 0, "characters": 0, "tokens": 0})
    with args.input.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                item = json.loads(line)
                language, text = item["language"], item["text"]
                if not isinstance(language, str) or not isinstance(text, str):
                    raise ValueError("language and text must be strings")
            except (json.JSONDecodeError, KeyError, ValueError, TypeError) as exc:
                parser.error(f"invalid JSONL line {line_number}: {exc}")
            normalized = prepare_text(text)
            if not normalized:
                continue
            bucket = totals[language]
            bucket["examples"] += 1
            bucket["characters"] += len(normalized)
            bucket["tokens"] += len(tokenizer.encode(normalized))
    report = {}
    for language, values in sorted(totals.items()):
        report[language] = {
            **values,
            "tokens_per_character": round(values["tokens"] / values["characters"], 4),
        }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
