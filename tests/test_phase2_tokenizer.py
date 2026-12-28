"""Phase 2 corpus governance and optional tokenizer tests (stdlib-only)."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from aether_brain.language.corpus import (
    CorpusManifestError, prepare_text, validate_manifest,
)
from aether_brain.language.sentencepiece_adapter import (
    SentencePieceTokenizer, TokenizerArtifactError,
)


class PhaseTwoTests(unittest.TestCase):
    def test_prepare_text_nfc_and_whitespace(self):
        self.assertEqual(prepare_text(" cafe\u0301  আমি\nভালো "), "café আমি ভালো")

    def test_prepare_text_can_preserve_whitespace(self):
        self.assertEqual(prepare_text("a  b\n", collapse_whitespace=False), "a  b\n")

    def test_prepare_text_rejects_non_string(self):
        with self.assertRaises(TypeError):
            prepare_text(None)

    def _manifest(self, root, files):
        sources = []
        for name, content in files:
            (root / name).write_bytes(content)
            sources.append({
                "path": name, "license": "CC0-1.0", "origin": "synthetic test fixture",
                "languages": ["en", "bn"], "sha256": hashlib.sha256(content).hexdigest(),
            })
        path = root / "manifest.json"
        path.write_text(json.dumps({"version": 1, "sources": sources}), encoding="utf-8")
        return path

    def test_valid_manifest_checks_hashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._manifest(Path(tmp), [("sample.txt", "hello\n".encode())])
            result = validate_manifest(path)
            self.assertEqual(result["sources_checked"], 1)

    def test_manifest_rejects_missing_license(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = self._manifest(root, [("a.txt", b"abc")])
            data = json.loads(path.read_text())
            del data["sources"][0]["license"]
            path.write_text(json.dumps(data))
            with self.assertRaises(CorpusManifestError):
                validate_manifest(path)

    def test_manifest_rejects_hash_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._manifest(Path(tmp), [("a.txt", b"abc")])
            (Path(tmp) / "a.txt").write_bytes(b"changed")
            with self.assertRaises(CorpusManifestError):
                validate_manifest(path)

    def test_manifest_rejects_duplicate_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._manifest(Path(tmp), [("a.txt", b"same"), ("b.txt", b"same")])
            with self.assertRaises(CorpusManifestError):
                validate_manifest(path)

    def test_manifest_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "manifestdir"
            root.mkdir()
            (base / "outside.txt").write_text("x")
            data = {"version": 1, "sources": [{
                "path": "../outside.txt", "license": "CC0", "origin": "test",
                "languages": ["en"], "sha256": hashlib.sha256(b"x").hexdigest(),
            }]}
            path = root / "manifest.json"
            path.write_text(json.dumps(data))
            with self.assertRaises(CorpusManifestError):
                validate_manifest(path)

    def test_missing_model_has_actionable_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(TokenizerArtifactError):
                SentencePieceTokenizer(Path(tmp) / "missing.model")


if __name__ == "__main__":
    unittest.main()
