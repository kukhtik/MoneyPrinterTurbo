import os
import tempfile
import unittest
from unittest import mock

from app.services import voice as vs


class TestGeminiTtsModel(unittest.TestCase):
    """gemini_tts_model must be normalized and actually passed to the SDK."""

    def _run(self, configured_model):
        model = mock.Mock()
        model.generate_content.return_value = mock.Mock(candidates=[])
        app_config = dict(
            vs.config.app, gemini_api_key="test-key", gemini_tts_model=configured_model
        )
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch("google.generativeai.configure"), mock.patch(
                "google.generativeai.GenerativeModel", return_value=model
            ) as model_cls, mock.patch.object(vs.config, "app", app_config):
                result = vs.gemini_tts(
                    text="hello",
                    voice_name="Zephyr",
                    voice_rate=1.0,
                    voice_file=os.path.join(tmp, "speech.mp3"),
                )
        self.assertIsNone(result)
        return model_cls

    def test_configured_model_is_trimmed_and_used(self):
        model_cls = self._run("  custom-tts-model  ")
        model_cls.assert_called_once_with("custom-tts-model")

    def test_blank_model_falls_back_to_default(self):
        model_cls = self._run("   ")
        model_cls.assert_called_once_with(vs.DEFAULT_GEMINI_TTS_MODEL)


if __name__ == "__main__":
    unittest.main()
