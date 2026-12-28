# Phase 2 multilingual corpus policy

AETHER must only train on text whose reuse and processing rights are documented. A source is not approved merely because it is publicly accessible.

## Required source record

Every source entry in a local JSON manifest must include:
- `path`: path relative to the manifest directory;
- `license`: exact license identifier or written permission reference;
- `origin`: publisher, dataset name, or provenance URL;
- `languages`: BCP-47-style language codes represented;
- `sha256`: SHA-256 digest of the exact file bytes.

The validator rejects missing metadata, missing files, path traversal, malformed hashes, content/hash mismatches, and duplicate content. A valid manifest confirms bookkeeping and file integrity; it does not independently verify that a license claim is true. A human must review the license terms and permitted uses.

## Excluded material

Do not include private conversations, personal data, credentials, copyrighted books/articles without permission, scraped material with unclear terms, or data whose license prohibits the intended model-training use. Do not upload raw corpora to Git.

## Preparation and splitting

Use UTF-8 text, NFC normalization, and deterministic whitespace handling. Do not transliterate, strip diacritics, or lowercase globally. Deduplicate exact files before splitting. Split by source/document rather than randomly splitting adjacent passages from the same source. Keep test/evaluation data out of tokenizer training where feasible and document any unavoidable overlap.

## Language balance and reporting

Retain the 25 target languages from Phase 1. Record counts and metrics per language; pooled scores alone are insufficient. Include native scripts, digits, punctuation, combining marks, code-switching, and romanized/code-mixed examples (including Banglish and Hinglish). Romanized samples are evaluation styles, not a claim of native-language coverage.

## Reproducibility

Record the manifest hash, source revisions, preprocessing version, SentencePiece version, model type, vocabulary size, character coverage, and randomization settings with each run. Compare BPE and Unigram on the same corpus snapshot. Review token fertility and sequence expansion per language before selecting a default model.
