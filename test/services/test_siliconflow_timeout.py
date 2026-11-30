import os
import tempfile
import unittest
from unittest import mock

from app.services import voice


class TestSiliconFlowTimeout(unittest.TestCase):
    """SiliconFlow TTS must not hang the pipeline on a stalled socket."""

    def test_siliconflow_request_has_timeout(self):
        response = mock.Mock()
        response.status_code = 200
        response.content = b"not-a-real-mp3"

        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "speech.mp3")
            with mock.patch.object(
                voice.config, "siliconflow", {"api_key": "test-key"}
            ), mock.patch.object(
                voice.requests, "post", return_value=response
            ) as post:
                voice.siliconflow_tts("hello", "model", "voice", 1.0, target)

        self.assertIn("timeout", post.call_args.kwargs)


if __name__ == "__main__":
    unittest.main()
