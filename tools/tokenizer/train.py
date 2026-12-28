"""Train a reproducible SentencePiece BPE or Unigram model from a UTF-8 text file."""
from __future__ import annotations

import argparse
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="Prepared UTF-8 text file")
    parser.add_argument("--model-prefix", required=True)
    parser.add_argument("--model-type", choices=("bpe", "unigram"), required=True)
    parser.add_argument("--vocab-size", type=int, choices=(8000, 16000, 24000), default=8000)
    parser.add_argument("--character-coverage", type=float, default=0.9999)
    args = parser.parse_args()
    if not args.input.is_file():
        parser.error(f"input file does not exist: {args.input}")
    if not 0.98 <= args.character_coverage <= 1.0:
        parser.error("character coverage must be between 0.98 and 1.0")
    try:
        import sentencepiece as spm
    except ImportError:
        parser.error("install optional dependencies with: python -m pip install -r requirements-tokenizer.txt")
    spm.SentencePieceTrainer.train(
        input=str(args.input),
        model_prefix=args.model_prefix,
        model_type=args.model_type,
        vocab_size=args.vocab_size,
        character_coverage=args.character_coverage,
        normalization_rule_name="identity",  # Inputs are NFC-normalized by the preparation step.
        shuffle_input_sentence=False,
        input_sentence_size=0,
        hard_vocab_limit=False,
        num_threads=1,
    )
    print(f"Created {args.model_prefix}.model and {args.model_prefix}.vocab")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
