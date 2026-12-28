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

    def test_causal_mask_prevents_future_token_influence(self):
        from aether_brain.model.tiny_transformer import TinyTransformerLM, TransformerConfig

        torch.manual_seed(7)
        model = TinyTransformerLM(TransformerConfig(vocab_size=16, max_seq_len=8, d_model=16, n_heads=4, n_layers=2, dropout=0.0)).eval()
        first = model(torch.tensor([[1, 2, 3]], dtype=torch.long))[0, 0]
        changed_future = model(torch.tensor([[1, 9, 8]], dtype=torch.long))[0, 0]
        self.assertTrue(torch.allclose(first, changed_future, atol=1e-6, rtol=1e-6))


if __name__ == "__main__":
    unittest.main()
