# AETHER Phase 3 — first locally trained language model

## Scope

Phase 3 adds a small decoder-only Transformer, a reproducible training script, and a local text-continuation CLI. It is an experimental foundation, not a capable assistant and not a production chat backend. It does not modify `main.py`, the live provider router, database, memory, secrets, or Render configuration.

The model learns only from the corpus supplied by the operator. The repository does not bundle scraped, private, or unlicensed training text and the scripts do not download data.

## Install optional tooling

```bash
python -m pip install -r requirements-model.txt
```

PyTorch is deliberately excluded from production `requirements.txt`. CPU training is supported; CUDA is used automatically when available.

## Prepare a rights-cleared corpus

Create a UTF-8 text file with one document or paragraph per line. Use text you own or have permission to use. Keep source and license records alongside your corpus, following `docs/PHASE2_CORPUS_POLICY.md`. Do not put private conversations, credentials, or personal records into training data.

## Train

```bash
python tools/train_tiny_model.py --corpus /path/to/approved-corpus.txt --output artifacts/aether-tiny.pt --epochs 5
```

The starter defaults are intentionally small (128-dimensional hidden state, four attention heads, four layers, 128-token context). Tune only after measuring memory use and loss. The training script prints mean training loss per epoch and stores the corpus SHA-256, configuration, vocabulary, and model weights in the checkpoint.

## Generate a continuation

```bash
python tools/generate_tiny_model.py --checkpoint artifacts/aether-tiny.pt --prompt "AETHER is"
```

Generation is a next-token continuation, not instruction-following chat. The current Phase 1/2 Unicode tokenizer is a transparent word/punctuation baseline; it is not SentencePiece and does not yet provide robust segmentation for every language. This phase does not establish multilingual fluency.

## Completion criteria

- Model forward pass and causal attention tests pass.
- Training can complete on a small, approved corpus and produces a loadable checkpoint.
- Local generation runs without any hosted AI API.
- Training loss and corpus provenance are recorded.
- No production routing is changed until later evaluation demonstrates useful quality and a safe integration plan is reviewed.

A successful smoke test proves the training pipeline runs. It does not prove that the model is useful, knowledgeable, multilingual, or comparable to hosted assistants.
