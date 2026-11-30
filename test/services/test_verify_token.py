import unittest
from unittest import mock

from app.controllers import base
from app.config import config
from app.models.exception import HttpException


class TestVerifyToken(unittest.TestCase):
    def setUp(self):
        self._original_key = config.app.get("api_key")
        config.app["api_key"] = "correct-key"
        self.request = mock.Mock()
        self.request.url = "http://test/api/v1/tasks"
        self.request.headers = {"x-api-key": "correct-key", "user-agent": "test"}

    def tearDown(self):
        config.app["api_key"] = self._original_key

    def test_valid_key_is_accepted(self):
        base.verify_token(self.request)

    def test_wrong_key_is_rejected(self):
        self.request.headers["x-api-key"] = "wrong-key"
        with self.assertRaises(HttpException) as ctx:
            base.verify_token(self.request)
        self.assertEqual(401, ctx.exception.status_code)

    def test_comparison_is_constant_time(self):
        with mock.patch.object(
            base.secrets, "compare_digest", return_value=True
        ) as compare_digest:
            base.verify_token(self.request)
        compare_digest.assert_called_once()

    def test_non_ascii_token_is_rejected_without_type_error(self):
        self.request.headers["x-api-key"] = "ключ"
        with self.assertRaises(HttpException) as ctx:
            base.verify_token(self.request)
        self.assertEqual(401, ctx.exception.status_code)


if __name__ == "__main__":
    unittest.main()
