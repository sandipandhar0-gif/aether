"""Generate a short continuation from an AETHER Phase 3 checkpoint."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import torch

from aether_brain.language.tokenizer import tokenize
from aether_brain.model.tiny_transformer import TinyTransformerLM, TransformerConfig

BOS, EOS, UNK = "<bos>", "<eos>", "<unk>"


def load_model(checkpoint_path: Path, device: torch.device):
    try:
        checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=True)
    except TypeError as exc:
        raise RuntimeError("PyTorch 2.2 or newer is required for safe checkpoint loading") from exc
    if not isinstance(checkpoint, dict) or checkpoint.get("format_version") != 1:
        raise ValueError("unsupported or invalid AETHER checkpoint format")
    config = TransformerConfig(**checkpoint["config"])
    vocab = checkpoint["vocab"]
    if not isinstance(vocab, dict) or len(vocab) != config.vocab_size:
        raise ValueError("checkpoint vocabulary does not match model configuration")
    model = TinyTransformerLM(config).to(device)
    model.load_state_dict(checkpoint["model_state_dict"], strict=True)
    model.eval()
    return model, vocab


@torch.inference_mode()
def generate(model, vocab: dict[str, int], prompt: str, max_new_tokens: int, temperature: float, top_k: int, device):
    inverse_vocab = {index: token for token, index in vocab.items()}
    ids = [vocab[BOS], *(vocab.get(piece, vocab[UNK]) for piece in tokenize(prompt))]
    for _ in range(max_new_tokens):
        context = torch.tensor([ids[-model.config.max_seq_len :]], dtype=torch.long, device=device)
        logits = model(context)[0, -1] / temperature
        if top_k:
            values, _ = torch.topk(logits, min(top_k, logits.numel()))
            logits[logits < values[-1]] = float("-inf")
        next_id = int(torch.multinomial(torch.softmax(logits, dim=-1), 1).item())
        if next_id == vocab.get(EOS):
            break
        ids.append(next_id)
    special = {BOS, EOS, "<pad>"}
    return " ".join(
        inverse_vocab.get(index, UNK) for index in ids[1:]
        if inverse_vocab.get(index, UNK) not in special
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", required=True, type=Path)
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--max-new-tokens", type=int, default=40)
    parser.add_argument("--temperature", type=float, default=0.8)
    parser.add_argument("--top-k", type=int, default=20)
    args = parser.parse_args()
    if args.max_new_tokens < 1 or args.temperature <= 0 or args.top_k < 0:
        parser.error("max-new-tokens and temperature must be positive; top-k cannot be negative")
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model, vocab = load_model(args.checkpoint, device)
    print(generate(model, vocab, args.prompt, args.max_new_tokens, args.temperature, args.top_k, device))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
