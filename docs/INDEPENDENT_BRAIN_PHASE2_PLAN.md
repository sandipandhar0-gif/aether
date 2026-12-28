# AETHER Independent Brain — Phase 2 Plan

## Goal

Replace the Phase 1 word/punctuation tokenizer baseline with a reproducible, multilingual subword-tokenizer workflow. Phase 2 prepares AETHER's text representation for later model training; it does **not** train a conversational language model or make AETHER independently intelligent.

## Guardrails

- Work only on the isolated `aether_brain` package and its tests/tools.
- Do not connect the tokenizer to production chat or change Groq → OpenRouter → Gnani routing.
- Do not change database schemas, user data, secrets, or Render settings.
- Do not commit raw corpora, copyrighted books/articles, private conversations, personal data, or credentials.
- Every corpus source must have a recorded origin, license/permission, language coverage, collection date, and preprocessing notes. Exclude sources whose reuse rights are unclear.
- Keep the Phase 1 Unicode tokenizer as a deterministic fallback and test baseline.
- Do not claim language fluency from tokenizer coverage.

## Target languages and input styles

Retain all 25 Phase 1 language targets: English, Bengali, Hindi, Urdu, Tamil, Telugu, Marathi, Gujarati, Punjabi, Kannada, Malayalam, Odia, Assamese, Nepali, Sinhala, Spanish, French, German, Portuguese, Arabic, Japanese, Korean, Chinese, Russian, and Indonesian.

Include native-script text, punctuation, digits, combining marks, code-switching, and romanized samples such as Banglish and Hinglish. Romanized/code-mixed examples are evaluation styles, not additional language claims.

## Work packages

### 2.1 Corpus governance and manifest

- Define a machine-readable corpus manifest format.
- Record source name/URL or local provenance, license, language tags, file hashes, byte counts, collection date, and preprocessing version.
- Provide a validation command that rejects missing license/provenance, empty files, unsupported encodings, and duplicate hashes.
- Keep corpora outside Git; commit only manifests, small synthetic fixtures, and documentation.
- Deduplicate exact documents first; document any later near-duplicate method and thresholds.

### 2.2 Text preparation

- Use explicit UTF-8 decoding and NFC normalization as the default canonical normalization.
- Preserve meaningful script marks, punctuation, digits, and language-specific characters.
- Avoid destructive transliteration or blanket lowercasing.
- Make whitespace cleanup deterministic and configurable.
- Keep source-level train/validation/test separation to reduce leakage.

### 2.3 Subword tokenizer experiments

- Evaluate SentencePiece BPE and Unigram using the same documented corpus snapshot.
- Start with a configurable vocabulary-size experiment (for example 8k, 16k, and 24k); choose the final size only after measurement against corpus size and language balance.
- Make special/control tokens explicit and versioned.
- Ensure a deterministic, tested fallback to the Phase 1 tokenizer when no trained model artifact is configured.
- Store model artifacts outside source control unless a deliberately tiny test artifact is needed.

### 2.4 Multilingual evaluation

Measure each language separately rather than relying only on a pooled average:
- token fertility (tokens per whitespace-delimited word where meaningful, plus characters per token for scripts without spaces);
- sequence-length expansion and token-count distribution;
- unknown/byte-fallback behaviour and round-trip reconstruction;
- normalization stability;
- coverage of punctuation, numerals, combining marks, emoji/symbols, and mixed scripts;
- code-switching and romanized input fragmentation.

Publish per-language results and the exact corpus/model configuration. Do not optimize only for high-resource languages.

### 2.5 Packaging and integration boundary

- Add a small API for loading a versioned tokenizer artifact and encoding/decoding text.
- Validate artifact paths and fail clearly if an artifact is missing or incompatible.
- Keep tokenizer loading optional; importing the Phase 1 engine must not require SentencePiece or download models.
- Do not wire the new tokenizer into the production AETHER request path in Phase 2.

## Proposed repository outputs

- `aether_brain/language/`: tokenizer interface and optional SentencePiece adapter.
- `tools/tokenizer/`: corpus-manifest validation, corpus preparation, training, and evaluation commands.
- `tests/`: deterministic unit tests plus synthetic multilingual fixtures.
- `docs/`: corpus policy, reproducible training instructions, evaluation methodology, and measured results.
- `artifacts/`: ignored local output directory; never commit real corpus dumps or large model files.

## Acceptance criteria

1. Existing Phase 1 tests continue to pass unchanged.
2. All 25 target languages have native-script and romanized/code-mixed evaluation samples where applicable.
3. Corpus validation rejects unknown licensing/provenance and duplicate content hashes.
4. Training and evaluation are reproducible from a documented manifest and configuration.
5. BPE and Unigram are compared on the same data/configuration.
6. Per-language metrics are emitted; no single aggregate score can hide poor coverage.
7. Encode/decode round trips preserve normalized input within documented tokenizer behaviour.
8. Missing optional dependencies or model artifacts produce actionable errors and do not break the existing app.
9. No production routing, memory, database, secrets, or deployment configuration changes.

## Suggested implementation order

1. Add corpus manifest schema, validation, and license/provenance documentation.
2. Add a multilingual synthetic fixture suite and corpus preprocessing tests.
3. Add the optional SentencePiece adapter and dependency isolation.
4. Add reproducible BPE/Unigram training commands.
5. Add per-language evaluation and a report template.
6. Run experiments on a small legally reusable corpus first; expand only after quality and resource costs are understood.
7. Review results before choosing a default vocabulary size or discussing later model training.

## Hardware and resource note

Phase 2 should support small experiments on ordinary CPU hardware. Large multilingual corpus processing or repeated tokenizer sweeps may be more practical on cloud compute. Keep vocabulary size, corpus size, and worker count configurable; avoid making a large download or expensive training run a prerequisite for app startup.

## Out of scope

- Training a Transformer or generating assistant responses.
- Adding long-term memory, reasoning, voice, vision, or web tools.
- Replacing any external provider.
- Enabling automatic deployment or changing the live Render service.
