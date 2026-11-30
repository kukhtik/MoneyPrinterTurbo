import os
import tempfile
import unittest

from app.services.state import FileState


class TestFileState(unittest.TestCase):
    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix=".json")
        os.close(fd)
        os.unlink(self.path)

    def tearDown(self):
        if os.path.exists(self.path):
            os.unlink(self.path)

    def test_tasks_survive_a_new_instance(self):
        state = FileState(self.path)
        state.update_task("t1", state=1, progress=100, videos=["/tasks/t1/final-1.mp4"], video_subject="Test")
        state.update_task("t2", state=4, progress=20)

        restored = FileState(self.path)
        task = restored.get_task("t1")
        self.assertEqual(1, task["state"])
        self.assertEqual(["/tasks/t1/final-1.mp4"], task["videos"])
        self.assertEqual("Test", task["video_subject"])
        self.assertEqual(2, restored.get_all_tasks(1, 10)[1])

    def test_delete_is_persisted(self):
        state = FileState(self.path)
        state.update_task("t1", state=1, progress=100)
        state.delete_task("t1")

        restored = FileState(self.path)
        self.assertIsNone(restored.get_task("t1"))

    def test_corrupt_file_does_not_crash_startup(self):
        with open(self.path, "w", encoding="utf-8") as f:
            f.write("{not-json")
        state = FileState(self.path)
        self.assertEqual(0, state.get_all_tasks(1, 10)[1])


if __name__ == "__main__":
    unittest.main()
