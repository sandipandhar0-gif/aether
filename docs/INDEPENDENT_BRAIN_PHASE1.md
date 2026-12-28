# AETHER Independent Brain — Phase 1

## Goal

Create a provider-independent foundation that can later host a language model trained by the AETHER project. This phase does **not** claim to provide ChatGPT-level intelligence.

## What exists now

- `aether_brain.core.engine`: typed conversation messages, request validation, a backend interface, and explicit not-ready behavior when no local model is installed.
- `aether_brain.language.tokenizer`: a small Unicode-aware baseline tokenizer for English, Bengali, Hindi and other scripts. It is a research baseline, not a trained BPE/SentencePiece tokenizer.
- `aether_brain.personality`: a small configuration object kept separate from model weights.

## Safety and rollout

- Existing Groq → OpenRouter → Gnani production routing is untouched.
- The independent engine does not call external APIs.
- It is not connected to production chat yet.
- No database schema, user data, secrets, or deployment settings are changed.
- The engine raises `ModelNotReadyError` until a real local model backend is implemented; it never invents a response to look intelligent.

## Next milestones

1. Add tokenizer fixtures and multilingual regression tests.
2. Design a reproducible text-corpus preparation and data-quality pipeline.
3. Evaluate a subword tokenizer (BPE or Unigram) against Bengali, Banglish, Hindi and English samples.
4. Build a tiny, locally runnable language-model training experiment and measure what the development laptop can handle.
5. Only after measurable quality and safety tests, consider routing selected local tasks through the model.

## Local tests

Run from the repository root:

```powershell
python -m unittest discover -s tests -p "test_independent_brain.py" -v
```
