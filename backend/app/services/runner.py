import logging
import queue
import threading
from collections.abc import Callable

logger = logging.getLogger(__name__)

TASK_JOB_TYPES = {
    "provision_group": "provision",
    "rerun_ansible": "rerun",
    "destroy_group": "destroy",
}


class JobRunner:
    """Runs submitted jobs one at a time on a single background thread."""

    def __init__(
        self,
        tasks: dict[str, Callable[[str], None]],
        *,
        on_failure: Callable[[str, str], None] | None = None,
    ):
        self.tasks = dict(tasks)
        self.on_failure = on_failure
        self._queue: queue.Queue[tuple[str, str]] = queue.Queue()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def submit(self, task_name: str, group_id: str) -> None:
        if task_name not in self.tasks:
            raise KeyError(f"unknown task {task_name}")
        self._queue.put((task_name, group_id))

    def start(self) -> None:
        if self._thread is not None:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="infrapilot-jobs", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                task_name, group_id = self._queue.get(timeout=0.05)
            except queue.Empty:
                continue

            try:
                self.tasks[task_name](group_id)
            except Exception as error:
                logger.exception("task %s failed for group %s", task_name, group_id)
                self._record_failure(task_name, group_id, error)

    def _record_failure(self, task_name: str, group_id: str, error: Exception) -> None:
        if self.on_failure is None:
            return
        try:
            self.on_failure(task_name, group_id)
        except Exception:
            logger.exception("could not record the failure of %s", task_name)
