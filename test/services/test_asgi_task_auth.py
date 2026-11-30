import os
import shutil
import unittest
import uuid

from fastapi.testclient import TestClient

from app.asgi import app
from app.config import config
from app.utils import utils


class TestTaskFileAuth(unittest.TestCase):
    """Task artifacts must not bypass the API key check."""

    def setUp(self):
        self.task_id = f"test-auth-{uuid.uuid4().hex}"
        self.task_dir = os.path.join(utils.task_dir(), self.task_id)
        os.makedirs(self.task_dir, exist_ok=True)
        self.artifact = os.path.join(self.task_dir, "artifact.mp4")
        with open(self.artifact, "wb") as f:
            f.write(b"artifact-bytes" * 256)

        self.previous_key = config.app.get("api_key")
        config.app["api_key"] = "test-secret-key"
        self.client = TestClient(app)

    def tearDown(self):
        shutil.rmtree(self.task_dir, ignore_errors=True)
        config.app["api_key"] = self.previous_key

    def test_task_file_without_api_key_is_rejected(self):
        response = self.client.get(f"/tasks/{self.task_id}/artifact.mp4")
        self.assertEqual(401, response.status_code)

    def test_task_file_with_valid_api_key_is_served(self):
        response = self.client.get(
            f"/tasks/{self.task_id}/artifact.mp4",
            headers={"x-api-key": "test-secret-key"},
        )
        self.assertEqual(200, response.status_code)
        self.assertEqual(b"artifact-bytes" * 256, response.content)


if __name__ == "__main__":
    unittest.main()
