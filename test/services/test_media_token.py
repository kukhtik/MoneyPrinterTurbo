import time
import unittest
import uuid
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from app.asgi import app
from app.config import config
from app.controllers import base
from app.models.exception import HttpException
from app.utils import utils


class TestMediaToken(unittest.TestCase):
    def setUp(self):
        self._original_key = config.app.get("api_key")
        config.app["api_key"] = "correct-key"
        self.client = TestClient(app)

    def tearDown(self):
        config.app["api_key"] = self._original_key

    def _request(self, path, expires, signature):
        request = mock.Mock()
        request.url = f"http://test{path}?expires={expires}&signature={signature}"
        request.headers = {}
        request.query_params = {
            "expires": str(expires),
            "signature": signature,
        }
        return request

    def test_valid_signature_is_accepted_for_media(self):
        path = "/api/v1/stream/tasks/t/final-1.mp4"
        token = base.create_media_token(path, ttl=60)
        base.verify_token(self._request(path, token["expires"], token["signature"]))

    def test_tampered_signature_is_rejected(self):
        path = "/api/v1/stream/tasks/t/final-1.mp4"
        token = base.create_media_token(path, ttl=60)
        request = self._request(path, token["expires"], "0" * 64)
        with self.assertRaises(HttpException) as ctx:
            base.verify_token(request)
        self.assertEqual(401, ctx.exception.status_code)

    def test_signature_is_bound_to_the_path(self):
        path = "/api/v1/stream/tasks/t/final-1.mp4"
        token = base.create_media_token(path, ttl=60)
        request = self._request(
            "/api/v1/stream/tasks/t/other.mp4",
            token["expires"],
            token["signature"],
        )
        with self.assertRaises(HttpException) as ctx:
            base.verify_token(request)
        self.assertEqual(401, ctx.exception.status_code)

    def test_expired_signature_is_rejected(self):
        path = "/api/v1/stream/tasks/t/final-1.mp4"
        token = base.create_media_token(path, ttl=-1)
        request = self._request(path, token["expires"], token["signature"])
        with self.assertRaises(HttpException) as ctx:
            base.verify_token(request)
        self.assertEqual(401, ctx.exception.status_code)

    def test_signature_does_not_unlock_non_media_routes(self):
        path = "/api/v1/config"
        token = base.create_media_token(path, ttl=60)
        request = self._request(path, token["expires"], token["signature"])
        with self.assertRaises(HttpException) as ctx:
            base.verify_token(request)
        self.assertEqual(401, ctx.exception.status_code)

    def test_media_token_endpoint_requires_header_and_signs_path(self):
        path = "/api/v1/stream/tasks/t/final-1.mp4"
        unauthorized = self.client.post("/api/v1/media-token", json={"path": path})
        self.assertEqual(401, unauthorized.status_code)

        response = self.client.post(
            "/api/v1/media-token",
            json={"path": path},
            headers={"x-api-key": "correct-key"},
        )
        self.assertEqual(200, response.status_code)
        signed = response.json()["data"]["url"]
        self.assertIn("signature=", signed)
        self.assertIn("expires=", signed)

        # The signed URL reaches the file handler (404 for a missing file),
        # not the auth layer (401).
        media = self.client.get(signed)
        self.assertEqual(404, media.status_code)

    def test_media_token_endpoint_rejects_other_paths(self):
        response = self.client.post(
            "/api/v1/media-token",
            json={"path": "/etc/passwd"},
            headers={"x-api-key": "correct-key"},
        )
        self.assertEqual(400, response.status_code)

    def test_token_has_expected_ttl(self):
        token = base.create_media_token("/api/v1/stream/x.mp4", ttl=60)
        self.assertGreaterEqual(token["expires"], int(time.time()) + 55)

    def test_signed_stream_and_download_serve_the_file(self):
        task_id = str(uuid.uuid4())
        task_dir = Path(utils.task_dir()) / task_id
        task_dir.mkdir(parents=True, exist_ok=True)
        payload = b"\x00\x00\x00\x18ftypmp42" + b"0" * 128
        (task_dir / "final-1.mp4").write_bytes(payload)
        try:
            for route in ("stream", "download"):
                path = f"/api/v1/{route}/tasks/{task_id}/final-1.mp4"
                token = base.create_media_token(path, ttl=60)
                response = self.client.get(
                    f"{path}?expires={token['expires']}&signature={token['signature']}"
                )
                self.assertIn(response.status_code, (200, 206), route)
                self.assertEqual(payload, response.content, route)
        finally:
            for child in task_dir.iterdir():
                child.unlink()
            task_dir.rmdir()


if __name__ == "__main__":
    unittest.main()
