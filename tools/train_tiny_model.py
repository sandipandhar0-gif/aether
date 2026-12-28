"""Train AETHER's first tiny decoder-only Transformer from a UTF-8 text corpus.

The corpus must be rights-cleared. This script never downloads or scrapes data.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
from pathlib import Path

import torch
from torch.nn.utils import clip_grad_norm_
from torch.utils.data import DataLoader, Dataset

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from aether_brain.language.tokenizer import tokenize
from aether_brain.model.tiny_transformer import TinyTransformerLM, TransformerConfig

PAD, UNK, BOS, EOS = "<pad>", "<unk>", "<bos>", "<eos>"
SPECIAL_TOKENS = [PAD, UNK, BOS, EOS]


class TokenWindowDataset(Dataset):
    def __init__(self, lines: list[str], vocab: dict[str, int], max_seq_len: int) -> None:
        self.examples: list[list[int]] = []
        unknown_id = vocab[UNK]
        for line in lines:
            pieces = tokenize(line)
            if not pieces:
                continue
            ids = [vocab[BOS], *(vocab.get(piece, unknown_id) for piece in pieces), vocab[EOS]]
            for start in range(0, len(ids) - 1, max_seq_len):
                window = ids[start : start + max_seq_len + 1]
                if len(window) >= 2:
                    self.examples.append(window)

    def __len__(self) -> int:
        return len(self.examples)

    def __getitem__(self, index: int) -> list[int]:
        return self.examples[index]


def collate_batch(examples: list[list[int]]) -> tuple[torch.Tensor, torch.Tensor]:
    width = max(len(item) - 1 for item in examples)
    inputs = torch.full((len(examples), width), 0, dtype=torch.long)
    targets = torch.full((len(examples), width), -100, dtype=torch.long)
    for row, item in enumerate(examples):
        inputs[row, : len(item) - 1] = torch.tensor(item[:-1], dtype=torch.long)
        targets[row, : len(item) - 1] = torch.tensor(item[1:], dtype=torch.long)
    return inputs, targets


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", required=True, type=Path, help="Rights-cleared UTF-8 text; one document/paragraph per line")
    parser.add_argument("--output", type=Path, default=Path("artifacts/aether-tiny.pt"))
    parser.add_argument("--epochs", type=int, default=5)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--max-seq-len", type=int, default=128)
    parser.add_argument("--d-model", type=int, default=128)
    parser.add_argument("--heads", type=int, default=4)
    parser.add_argument("--layers", type=int, default=4)
    parser.add_argument("--dropout", type=float, default=0.1)
    parser.add_argument("--learning-rate", type=float, default=3e-4)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--max-vocab-size", type=int, default=16000)
    args = parser.parse_args()

    if not args.corpus.is_file():
        parser.error(f"corpus file does not exist: {args.corpus}")
    if args.epochs < 1 or args.batch_size < 1 or args.max_vocab_size < len(SPECIAL_TOKENS):
        parser.error("epochs, batch-size and max-vocab-size must be positive and valid")
    if args.learning_rate <= 0:
        parser.error("learning-rate must be positive")

    raw = args.corpus.read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        parser.error(f"corpus must be valid UTF-8: {exc}")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(lines) < 2:
        parser.error("provide at least two non-empty corpus lines")

    random.seed(args.seed)
    torch.manual_seed(args.seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(args.seed)

    frequencies: dict[str, int] = {}
    for line in lines:
        for piece in tokenize(line):
            frequencies[piece] = frequencies.get(piece, 0) + 1
    ranked = sorted(frequencies.items(), key=lambda item: (-item[1], item[0]))
    tokens = SPECIAL_TOKENS + [
        token for token, _ in ranked[: args.max_vocab_size - len(SPECIAL_TOKENS)]
        if token not in SPECIAL_TOKENS
    ]
    vocab = {token: index for index, token in enumerate(tokens)}
    dataset = TokenWindowDataset(lines, vocab, args.max_seq_len)
    if len(dataset) < 2:
        parser.error("corpus produced fewer than two training windows; add more text")

    config = TransformerConfig(
        vocab_size=len(vocab), max_seq_len=args.max_seq_len, d_model=args.d_model,
        n_heads=args.heads, n_layers=args.layers, dropout=args.dropout,
    )
    model = TinyTransformerLM(config)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model.to(device)
    loader = DataLoader(dataset, batch_size=args.batch_size, shuffle=True, collate_fn=collate_batch)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.learning_rate)
    criterion = torch.nn.CrossEntropyLoss(ignore_index=-100)

    for epoch in range(1, args.epochs + 1):
        model.train()
        total_loss = 0.0
        batches = 0
        for input_ids, targets in loader:
            input_ids, targets = input_ids.to(device), targets.to(device)
            optimizer.zero_grad(set_to_none=True)
            logits = model(input_ids)
            loss = criterion(logits.reshape(-1, config.vocab_size), targets.reshape(-1))
            if not torch.isfinite(loss):
                raise RuntimeError("non-finite training loss; stopping instead of saving a bad checkpoint")
            loss.backward()
            clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            total_loss += float(loss.detach().cpu())
            batches += 1
        print(f"epoch {epoch}/{args.epochs} - mean_loss={total_loss / batches:.4f}")

    checkpoint = {
        "format_version": 1,
        "config": config.to_dict(),
        "vocab": vocab,
        "model_state_dict": {key: value.detach().cpu() for key, value in model.state_dict().items()},
        "metadata": {
            "corpus_sha256": hashlib.sha256(raw).hexdigest(),
            "corpus_lines": len(lines),
            "training_windows": len(dataset),
            "epochs": args.epochs,
            "seed": args.seed,
            "device": str(device),
            "tokenizer": "AETHER Unicode baseline tokenizer (Phase 1/2)",
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix(args.output.suffix + ".tmp")
    torch.save(checkpoint, temporary)
    temporary.replace(args.output)
    print(json.dumps({"checkpoint": str(args.output), "vocab_size": len(vocab), "device": str(device)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
