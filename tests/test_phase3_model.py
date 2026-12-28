"""Phase 3 model tests; skipped when optional PyTorch is not installed."""
from __future__ import annotations

import unittest

try:
    import torch
except ImportError:
    torch = None


@unittest.skipIf(torch is None, "optional Phase 3 dependency PyTorch is not installed")
class Phase3ModelTests(unittest.TestCase):
    def test_forward_shape_and_finite_logits(self):
        from aether_brain.model.tiny_transformer import TinyTransformerLM, TransformerConfig

        config = TransformerConfig(vocab_size=32, max_seq_len=16, d_model=32, n_heads=4, n_layers=2, dropout=0.0)
        model = TinyTransformerLM(config).eval()
        logits = model(torch.tensor([[1, 4, 5, 6], [1, 7, 8, 0]], dtype=torch.long))
        self.assertEqual(tuple(logits.shape), (2, 4, 32))
        self.assertTrue(torch.isfinite(logits).all().item())

    def test_rejects_invalid_config_and_long_input(self):
        from aether_brain.model.tiny_transformer import TinyTransformerLM, TransformerConfig

        with self.assertRaises(ValueError):
            TransformerConfig(vocab_size=3)
        model = TinyTransformerLM(TransformerConfig(vocab_size=8, max_seq_len=4, d_model=16, n_heads=4, n_layers=1))
        with self.assertRaises(ValueError):
            model(torch.ones((1, 5), dtype=torch.long))

    def test_training_and_generation_cli_smoke(self):
        import subprocess
        import sys
        import tempfile
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            corpus = Path(directory) / "tiny-corpus.txt"
            checkpoint = Path(directory) / "tiny-model.pt"
            corpus.write_text(
                "AETHER learns from approved text.\\n"
                "A small language model predicts the next token.\\n"
                "This is a local training smoke test.\\n",
                encoding="utf-8",
            )
            subprocess.run(
                [
                    sys.executable, str(root / "tools" / "train_tiny_model.py"),
                    "--corpus", str(corpus), "--output", str(checkpoint),
                    "--epochs", "1", "--batch-size", "2", "--max-seq-len", "16",
                    "--d-model", "16", "--heads", "4", "--layers", "1",
                    "--dropout", "0", "--max-vocab-size", "64",
                ],
                cwd=root, check=True, capture_output=True, text=True, timeout=120,
            )
            self.assertTrue(checkpoint.is_file())
            generated = subprocess.run(
                [
                    sys.executable, str(root / "tools" / "generate_tiny_model.py"),
                    "--checkpoint", str(checkpoint), "--prompt", "AETHER",
                    "--max-new-tokens", "2",
                ],
                cwd=root, check=True, capture_output=True, text=True, timeout=120,
            )
            self.assertIsInstance(generated.stdout, str)

    def test_causal_mask_prevents_future_token_influence(self):
        from aether_brain.model.tiny_transformer import TinyTransformerLM, TransformerConfig

        torch.manual_seed(7)
        model = TinyTransformerLM(TransformerConfig(vocab_size=16, max_seq_len=8, d_model=16, n_heads=4, n_layers=2, dropout=0.0)).eval()
        first = model(torch.tensor([[1, 2, 3]], dtype=torch.long))[0, 0]
        changed_future = model(torch.tensor([[1, 9, 8]], dtype=torch.long))[0, 0]
        self.assertTrue(torch.allclose(first, changed_future, atol=1e-6, rtol=1e-6))


if __name__ == "__main__":
    unittest.main()
