import os
import tempfile
import unittest
from unittest import mock

from app.services import image_gen


class TestImageDownloadSsrfGuard(unittest.TestCase):
    """Image URLs from provider responses must pass the SSRF guard."""

    def test_unsafe_url_is_rejected_before_download(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "scene.png")
            with mock.patch.object(
                image_gen,
                "assert_safe_download_url",
                side_effect=ValueError("private address"),
            ), mock.patch.object(image_gen.requests, "get") as get:
                with self.assertRaises(ValueError):
                    image_gen._download_to(
                        "http://169.254.169.254/latest/meta-data", target
                    )

        get.assert_not_called()

    def test_safe_url_is_checked_and_downloaded(self):
        response = mock.Mock()
        response.content = b"image-bytes" * 256

        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "scene.png")
            with mock.patch.object(
                image_gen, "assert_safe_download_url"
            ) as guard, mock.patch.object(
                image_gen.requests, "get", return_value=response
            ) as get:
                result = image_gen._download_to("https://example.com/a.png", target)

        guard.assert_called_once_with("https://example.com/a.png")
        self.assertEqual(target, result)
        self.assertTrue(get.called)


if __name__ == "__main__":
    unittest.main()
