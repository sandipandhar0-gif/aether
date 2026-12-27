"""Regression tests for Cloudflare Workers AI image response handling."""
import base64
import unittest

from fastapi import HTTPException

from main import _decode_cloudflare_image, _image_mime_from_bytes


class CloudflareImageResponseTests(unittest.TestCase):
    def test_detects_supported_image_signatures(self):
        samples = [
            (b"\x89PNG\r\n\x1a\n" + b"payload", "image/png"),
            (b"\xff\xd8\xff" + b"payload", "image/jpeg"),
            (b"GIF89a" + b"payload", "image/gif"),
            (b"RIFF" + b"\x00\x00\x00\x00" + b"WEBP" + b"payload", "image/webp"),
        ]
        for image_bytes, expected in samples:
            with self.subTest(expected=expected):
                self.assertEqual(_image_mime_from_bytes(image_bytes), expected)

    def test_decodes_standard_workers_ai_result(self):
        image_bytes = b"\x89PNG\r\n\x1a\n" + b"test-image"
        encoded = base64.b64encode(image_bytes).decode("ascii")
        self.assertEqual(_decode_cloudflare_image({"result": {"image": encoded}}), (image_bytes, "image/png"))

    def test_decodes_data_uri_and_jpeg(self):
        image_bytes = b"\xff\xd8\xff" + b"jpeg-test"
        encoded = base64.b64encode(image_bytes).decode("ascii")
        self.assertEqual(
            _decode_cloudflare_image({"result": {"image": "data:image/jpeg;base64," + encoded}}),
            (image_bytes, "image/jpeg"),
        )

    def test_accepts_result_string_envelope(self):
        image_bytes = b"GIF89a" + b"gif-test"
        encoded = base64.b64encode(image_bytes).decode("ascii")
        self.assertEqual(_decode_cloudflare_image({"result": encoded}), (image_bytes, "image/gif"))

    def test_rejects_missing_or_non_image_payload(self):
        for payload in ({}, {"result": {"image": ""}}, {"result": {"image": base64.b64encode(b"not-image").decode("ascii")}}):
            with self.subTest(payload=payload):
                with self.assertRaises(HTTPException):
                    _decode_cloudflare_image(payload)


if __name__ == "__main__":
    unittest.main()
