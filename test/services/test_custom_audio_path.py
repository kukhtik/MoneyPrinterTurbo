import os
import tempfile
import unittest
from unittest import mock

from app.services import task
from app.utils import utils


class TestResolveCustomAudioFile(unittest.TestCase):
    """Only task-local and uploaded files may be used as custom audio."""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="mpt-audio-")
        self.task_id = "task-1"
        self.task_dir = os.path.join(self.root, "storage", "tasks", self.task_id)
        self.upload_dir = os.path.join(self.root, "storage", "temp")
        os.makedirs(self.task_dir)
        os.makedirs(self.upload_dir)

        self.task_audio = os.path.join(self.task_dir, "audio.mp3")
        self.upload_audio = os.path.join(self.upload_dir, "uploaded.mp3")
        for p in (self.task_audio, self.upload_audio):
            with open(p, "wb") as f:
                f.write(b"audio")

        self.patches = [
            mock.patch.object(utils, "root_dir", return_value=self.root),
            mock.patch.object(utils, "task_dir", side_effect=lambda tid=None: self.task_dir if tid == self.task_id else self.task_dir),
            mock.patch.object(utils, "storage_dir", side_effect=lambda *a, **k: self.upload_dir),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        import shutil

        shutil.rmtree(self.root, ignore_errors=True)

    def test_task_local_absolute_path_is_allowed(self):
        self.assertEqual(
            os.path.realpath(self.task_audio),
            task.resolve_custom_audio_file(self.task_id, self.task_audio),
        )

    def test_uploaded_relative_path_is_allowed(self):
        relative = os.path.relpath(self.upload_audio, self.root)
        self.assertEqual(
            os.path.realpath(self.upload_audio),
            task.resolve_custom_audio_file(self.task_id, relative),
        )

    def test_server_file_outside_allowed_roots_is_rejected(self):
        with self.assertRaises(ValueError):
            task.resolve_custom_audio_file(self.task_id, "/etc/passwd")

    def test_relative_path_escaping_project_root_is_rejected(self):
        with self.assertRaises(ValueError):
            task.resolve_custom_audio_file(self.task_id, "../../etc/passwd")

    def test_missing_file_is_rejected(self):
        with self.assertRaises(ValueError):
            task.resolve_custom_audio_file(
                self.task_id, os.path.join(self.task_dir, "missing.mp3")
            )

    def test_empty_value_means_no_custom_audio(self):
        self.assertEqual("", task.resolve_custom_audio_file(self.task_id, "  "))


if __name__ == "__main__":
    unittest.main()
