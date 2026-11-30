import unittest
from unittest import mock

from app.services import llm


class TestLLMHttpTimeouts(unittest.TestCase):
    """Provider HTTP calls must never block a task indefinitely."""

    def setUp(self):
        self._original_app = llm.config.app
        self.guard = mock.patch.object(llm.rate_limit, "guard")
        self.guard.start()

    def tearDown(self):
        self.guard.stop()
        llm.config.app = self._original_app

    def test_pollinations_request_has_timeout(self):
        llm.config.app = {
            "llm_provider": "pollinations",
            "pollinations_base_url": "https://example.test/openai",
            "pollinations_model_name": "openai-fast",
        }
        response = mock.Mock()
        response.json.return_value = {
            "choices": [{"message": {"content": "hello"}}]
        }

        with mock.patch.object(llm.requests, "post", return_value=response) as post:
            text = llm._generate_response("hi", _override_provider="pollinations")

        self.assertEqual("hello", text)
        self.assertIn("timeout", post.call_args.kwargs)

    def test_cloudflare_request_has_timeout(self):
        llm.config.app = {
            "llm_provider": "cloudflare",
            "cloudflare_api_key": "key",
            "cloudflare_model_name": "model",
            "cloudflare_account_id": "account",
        }
        response = mock.Mock()
        response.json.return_value = {"result": {"response": "hello"}}

        with mock.patch.object(llm.requests, "post", return_value=response) as post:
            text = llm._generate_response("hi", _override_provider="cloudflare")

        self.assertEqual("hello", text)
        self.assertIn("timeout", post.call_args.kwargs)


if __name__ == "__main__":
    unittest.main()
