import unittest

from fastapi.testclient import TestClient

from app.asgi import app


class TestSpaFallback(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_deep_link_serves_the_react_shell(self):
        for path in ("/library", "/prompts", "/settings"):
            response = self.client.get(path)
            self.assertEqual(200, response.status_code, path)
            self.assertIn("Storybeam", response.text, path)

    def test_unknown_api_path_is_not_masked_by_the_spa(self):
        response = self.client.get("/api/v1/definitely-not-a-route")
        self.assertEqual(404, response.status_code)
        self.assertEqual("application/json", response.headers["content-type"].split(";")[0])

    def test_missing_asset_is_a_real_404(self):
        response = self.client.get("/assets/does-not-exist.js")
        self.assertEqual(404, response.status_code)


if __name__ == "__main__":
    unittest.main()
