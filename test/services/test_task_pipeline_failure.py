import unittest
from types import SimpleNamespace
from unittest import mock

from app.models import const
from app.services import task


class TestTaskPipelineFailure(unittest.TestCase):
    """Unexpected pipeline errors must leave a queryable failed task."""

    def test_unexpected_exception_marks_task_failed(self):
        params = SimpleNamespace(video_source="story")

        with mock.patch.object(
            task, "generate_script", side_effect=RuntimeError("boom")
        ), mock.patch.object(task.sm.state, "update_task") as update_task:
            result = task.start("task-failure", params)

        self.assertIsNone(result)
        states = [call.kwargs.get("state") for call in update_task.call_args_list]
        self.assertIn(const.TASK_STATE_FAILED, states)


if __name__ == "__main__":
    unittest.main()
