import ast
import collections
import json
import os
import threading
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional

from loguru import logger

from app.config import config
from app.models import const
from app.utils import utils

# Maximum number of log lines stored per task (ring-buffer cap).
_LOG_LINES_CAP = 200

# Redis key prefix for the per-task log list.
_REDIS_LOG_KEY_PREFIX = "task_log:"

# Redis key prefix for batch state hashes.
_REDIS_BATCH_KEY_PREFIX = "batch:"


# Base class for state management
class BaseState(ABC):
    @abstractmethod
    def update_task(self, task_id: str, state: int, progress: int = 0, **kwargs):
        pass

    @abstractmethod
    def get_task(self, task_id: str):
        pass

    @abstractmethod
    def get_all_tasks(self, page: int, page_size: int):
        pass

    # ------------------------------------------------------------------
    # Per-task log buffer
    # ------------------------------------------------------------------

    @abstractmethod
    def append_task_log(self, task_id: str, line: str) -> None:
        """Append a log line to the task's ring buffer (capped at _LOG_LINES_CAP)."""
        pass

    @abstractmethod
    def get_task_log(self, task_id: str):
        """Return the list of log lines for the task (oldest-first)."""
        pass

    # ------------------------------------------------------------------
    # Batch state storage
    # ------------------------------------------------------------------

    @abstractmethod
    def set_batch(self, batch_id: str, data: Dict[str, Any]) -> None:
        """Persist/overwrite batch state."""
        pass

    @abstractmethod
    def update_batch(self, batch_id: str, **kwargs) -> None:
        """Merge kwargs into an existing (or new) batch state entry."""
        pass

    @abstractmethod
    def get_batch(self, batch_id: str) -> Optional[Dict[str, Any]]:
        """Return batch state dict or None if not found."""
        pass

    @abstractmethod
    def delete_batch(self, batch_id: str) -> None:
        """Remove a batch state entry."""
        pass


# Memory state management
class MemoryState(BaseState):
    def __init__(self):
        self._tasks = {}
        # Maps task_id -> deque of str (log lines, capped at _LOG_LINES_CAP)
        self._task_logs: Dict[str, collections.deque] = {}
        # Maps batch_id -> dict
        self._batches: Dict[str, Dict[str, Any]] = {}

    def get_all_tasks(self, page: int, page_size: int):
        start = (page - 1) * page_size
        end = start + page_size
        tasks = list(self._tasks.values())
        total = len(tasks)
        return tasks[start:end], total

    def update_task(
        self,
        task_id: str,
        state: int = const.TASK_STATE_PROCESSING,
        progress: int = 0,
        **kwargs,
    ):
        progress = int(progress)
        if progress > 100:
            progress = 100

        self._tasks[task_id] = {
            "task_id": task_id,
            "state": state,
            "progress": progress,
            **kwargs,
        }

    def get_task(self, task_id: str):
        task = self._tasks.get(task_id, None)
        if task is None:
            return None
        # Attach current log lines so callers get them via get_task()
        result = dict(task)
        result["log_lines"] = list(self._task_logs.get(task_id, []))
        return result

    def delete_task(self, task_id: str):
        if task_id in self._tasks:
            del self._tasks[task_id]
        if task_id in self._task_logs:
            del self._task_logs[task_id]

    # ------------------------------------------------------------------
    # Per-task log buffer
    # ------------------------------------------------------------------

    def append_task_log(self, task_id: str, line: str) -> None:
        if task_id not in self._task_logs:
            self._task_logs[task_id] = collections.deque(maxlen=_LOG_LINES_CAP)
        self._task_logs[task_id].append(str(line))

    def get_task_log(self, task_id: str):
        return list(self._task_logs.get(task_id, []))

    # ------------------------------------------------------------------
    # Batch state storage
    # ------------------------------------------------------------------

    def set_batch(self, batch_id: str, data: Dict[str, Any]) -> None:
        self._batches[batch_id] = dict(data)

    def update_batch(self, batch_id: str, **kwargs) -> None:
        if batch_id not in self._batches:
            self._batches[batch_id] = {}
        self._batches[batch_id].update(kwargs)

    def get_batch(self, batch_id: str) -> Optional[Dict[str, Any]]:
        return self._batches.get(batch_id, None)

    def delete_batch(self, batch_id: str) -> None:
        if batch_id in self._batches:
            del self._batches[batch_id]


# File-backed state for single-node deployments. Keeps the in-memory
# implementation (fast reads) and snapshots task metadata to disk after every
# mutation so completed videos stay in the Library after a restart.
class FileState(MemoryState):
    def __init__(self, path: Optional[str] = None):
        super().__init__()
        self._path = path or os.path.join(
            utils.storage_dir("state", create=True), "tasks.json"
        )
        self._lock = threading.RLock()
        self._load()

    def _load(self) -> None:
        if not os.path.exists(self._path):
            return
        try:
            with open(self._path, "r", encoding="utf-8") as f:
                raw = json.load(f)
        except (OSError, ValueError) as exc:
            logger.warning(f"ignoring unreadable state file {self._path}: {exc}")
            return

        tasks = raw.get("tasks") if isinstance(raw, dict) else None
        if isinstance(tasks, dict):
            for task_id, task in tasks.items():
                if isinstance(task, dict):
                    self._tasks[str(task_id)] = task

        batches = raw.get("batches") if isinstance(raw, dict) else None
        if isinstance(batches, dict):
            for batch_id, batch in batches.items():
                if isinstance(batch, dict):
                    self._batches[str(batch_id)] = batch

    def _save(self) -> None:
        with self._lock:
            payload = {"tasks": self._tasks, "batches": self._batches}
            tmp_path = f"{self._path}.tmp"
            try:
                os.makedirs(os.path.dirname(self._path), exist_ok=True)
                with open(tmp_path, "w", encoding="utf-8") as f:
                    json.dump(payload, f, ensure_ascii=False, default=str)
                os.replace(tmp_path, self._path)
            except OSError as exc:
                logger.warning(f"could not persist task state to {self._path}: {exc}")

    def update_task(
        self,
        task_id: str,
        state: int = const.TASK_STATE_PROCESSING,
        progress: int = 0,
        **kwargs,
    ):
        with self._lock:
            super().update_task(task_id, state=state, progress=progress, **kwargs)
            self._save()

    def delete_task(self, task_id: str):
        with self._lock:
            super().delete_task(task_id)
            self._save()

    def set_batch(self, batch_id: str, data: Dict[str, Any]) -> None:
        with self._lock:
            super().set_batch(batch_id, data)
            self._save()

    def update_batch(self, batch_id: str, **kwargs) -> None:
        with self._lock:
            super().update_batch(batch_id, **kwargs)
            self._save()

    def delete_batch(self, batch_id: str) -> None:
        with self._lock:
            super().delete_batch(batch_id)
            self._save()


# Redis state management
class RedisState(BaseState):
    def __init__(self, host="localhost", port=6379, db=0, password=None):
        import redis

        self._redis = redis.StrictRedis(host=host, port=port, db=db, password=password)

    def get_all_tasks(self, page: int, page_size: int):
        start = (page - 1) * page_size
        end = start + page_size
        tasks = []
        cursor = 0
        total = 0
        while True:
            cursor, keys = self._redis.scan(cursor, count=page_size)

            # Filter out non-task keys: task_log:* and batch:* are side-car
            # keys used for log buffers and batch state, not video task records.
            task_keys = []
            for key in keys:
                key_str = key.decode("utf-8") if isinstance(key, bytes) else key
                if key_str.startswith(_REDIS_LOG_KEY_PREFIX) or key_str.startswith(_REDIS_BATCH_KEY_PREFIX):
                    continue
                task_keys.append(key)

            batch_start = total
            batch_size = len(task_keys)
            total += batch_size

            # Redis SCAN 是分批返回 key。分页切片必须基于"当前批次起始索引"
            # 计算，而不能用累积后的 total 反推，否则第一页会切到空数组，
            # 第二页也可能只返回部分数据。
            if batch_start < end and total > start:
                slice_start = max(0, start - batch_start)
                slice_end = min(batch_size, end - batch_start)
                for key in task_keys[slice_start:slice_end]:
                    task_data = self._redis.hgetall(key)
                    task = {
                        k.decode("utf-8"): self._convert_to_original_type(v)
                        for k, v in task_data.items()
                    }
                    tasks.append(task)

            # 即使当前页已经取满，也要继续 SCAN 到 cursor=0，
            # 因为调用方需要准确 total 来渲染分页信息。
            if cursor == 0:
                break
        return tasks, total

    def update_task(
        self,
        task_id: str,
        state: int = const.TASK_STATE_PROCESSING,
        progress: int = 0,
        **kwargs,
    ):
        progress = int(progress)
        if progress > 100:
            progress = 100

        fields = {
            "task_id": task_id,
            "state": state,
            "progress": progress,
            **kwargs,
        }

        for field, value in fields.items():
            self._redis.hset(task_id, field, str(value))

    def get_task(self, task_id: str):
        task_data = self._redis.hgetall(task_id)
        if not task_data:
            return None

        task = {
            key.decode("utf-8"): self._convert_to_original_type(value)
            for key, value in task_data.items()
        }
        # Attach log lines from the separate Redis list key
        task["log_lines"] = self.get_task_log(task_id)
        return task

    def delete_task(self, task_id: str):
        self._redis.delete(task_id)
        self._redis.delete(f"{_REDIS_LOG_KEY_PREFIX}{task_id}")

    # ------------------------------------------------------------------
    # Per-task log buffer
    # ------------------------------------------------------------------

    def append_task_log(self, task_id: str, line: str) -> None:
        log_key = f"{_REDIS_LOG_KEY_PREFIX}{task_id}"
        pipe = self._redis.pipeline()
        pipe.rpush(log_key, str(line))
        # Keep only the last _LOG_LINES_CAP entries (trim from the left)
        pipe.ltrim(log_key, -_LOG_LINES_CAP, -1)
        pipe.execute()

    def get_task_log(self, task_id: str):
        log_key = f"{_REDIS_LOG_KEY_PREFIX}{task_id}"
        raw = self._redis.lrange(log_key, 0, -1)
        return [item.decode("utf-8") for item in raw]

    # ------------------------------------------------------------------
    # Batch state storage
    # ------------------------------------------------------------------

    def set_batch(self, batch_id: str, data: Dict[str, Any]) -> None:
        batch_key = f"{_REDIS_BATCH_KEY_PREFIX}{batch_id}"
        self._redis.delete(batch_key)
        for field, value in data.items():
            self._redis.hset(batch_key, field, json.dumps(value))

    def update_batch(self, batch_id: str, **kwargs) -> None:
        batch_key = f"{_REDIS_BATCH_KEY_PREFIX}{batch_id}"
        for field, value in kwargs.items():
            self._redis.hset(batch_key, field, json.dumps(value))

    def get_batch(self, batch_id: str) -> Optional[Dict[str, Any]]:
        batch_key = f"{_REDIS_BATCH_KEY_PREFIX}{batch_id}"
        raw = self._redis.hgetall(batch_key)
        if not raw:
            return None
        result = {}
        for k, v in raw.items():
            key_str = k.decode("utf-8")
            val_str = v.decode("utf-8")
            try:
                result[key_str] = json.loads(val_str)
            except (ValueError, TypeError):
                result[key_str] = val_str
        return result

    def delete_batch(self, batch_id: str) -> None:
        self._redis.delete(f"{_REDIS_BATCH_KEY_PREFIX}{batch_id}")

    @staticmethod
    def _convert_to_original_type(value):
        """
        Convert the value from byte string to its original data type.
        You can extend this method to handle other data types as needed.
        """
        value_str = value.decode("utf-8")

        try:
            # try to convert byte string array to list
            return ast.literal_eval(value_str)
        except (ValueError, SyntaxError):
            pass

        if value_str.isdigit():
            return int(value_str)
        # Add more conversions here if needed
        return value_str


# Global state
_enable_redis = config.app.get("enable_redis", False)
_redis_host = config.app.get("redis_host", "localhost")
_redis_port = config.app.get("redis_port", 6379)
_redis_db = config.app.get("redis_db", 0)
_redis_password = config.app.get("redis_password", None)

state = (
    RedisState(
        host=_redis_host, port=_redis_port, db=_redis_db, password=_redis_password
    )
    if _enable_redis
    else FileState()
)
