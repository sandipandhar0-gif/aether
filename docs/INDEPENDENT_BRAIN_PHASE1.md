# AETHER Independent Brain — Phase 1

## Goal

Build a provider-independent foundation for a language model trained by the AETHER project. This is an engineering foundation, **not yet a conversational AI model**, and it does not claim ChatGPT-level intelligence or fluency.

## Multilingual-first scope

The initial language catalog contains 25 target languages:

- South Asia: English, Bengali, Hindi, Urdu, Tamil, Telugu, Marathi, Gujarati, Punjabi, Kannada, Malayalam, Odia, Assamese, Nepali, and Sinhala.
- International: Spanish, French, German, Portuguese, Arabic, Japanese, Korean, Chinese, Russian, and Indonesian.

Language tags and script labels are metadata for planning, data collection, and evaluation. They do not imply that a trained model already understands or generates each language. Romanized and code-mixed input (including Banglish and Hinglish) will be evaluated as input styles, not treated as separate languages.

## What exists now

- `aether_brain.core.engine`: validated conversation messages, immutable request snapshots, a local backend interface, and explicit not-ready behaviour when no local model is installed.
- `aether_brain.language.tokenizer`: an NFC-normalizing Unicode baseline that keeps letters, numbers, and combining marks together. It is not a trained BPE/Unigram tokenizer and does not perform language-specific segmentation for every script.
- `aether_brain.language.languages`: the initial 25-language target catalog.
- `aether_brain.personality`: a small configuration object kept separate from model weights.

## Safety and rollout

- Existing Groq → OpenRouter → Gnani production routing is untouched.
- The independent engine does not call external APIs and is not connected to production chat.
- No database schema, user data, secrets, or deployment settings are changed.
- The engine raises `ModelNotReadyError` until a real local model backend is implemented; it never invents an answer to look intelligent.
- Tokenizer coverage is not a claim of equal model quality. Each language needs licensed training data, representative evaluation, and measured quality before being described as supported for fluent generation.

## Next milestones

1. Build a licensed, deduplicated, documented multilingual corpus pipeline.
2. Add language-balanced tokenizer fixtures, including native scripts, combining marks, romanized text, and code-switching.
3. Train and compare a shared SentencePiece BPE/Unigram tokenizer; measure fertility and unknown/fragmentation rates per language.
4. Build a tiny locally runnable language-model experiment and evaluate next-token loss and generation quality per language.
5. Add conversation memory and reasoning as separately tested modules.
6. Only after measurable quality and safety tests, consider routing selected local tasks through the independent model.

## Local tests

Run from the repository root:

```powershell
python -m unittest discover -s tests -p "test_independent_brain.py" -v
```
