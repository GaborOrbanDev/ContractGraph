import logging
import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

log = logging.getLogger(__name__)


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


@dataclass
class Job:
    id: str
    name: str
    status: JobStatus = JobStatus.QUEUED
    detail: str = "waiting for the extractor"
    result: Any = None
    error: str | None = None
    started_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    finished_at: datetime | None = None


class JobRegistry:
    """Background work, in memory, run by FastAPI's BackgroundTasks.

    Extractions run one at a time. That is not about load: linking compares
    against a snapshot taken before the run, so two concurrent extractions would
    both see the store as it was and the second could not link to the first.
    """

    def __init__(self):
        self._jobs: dict[str, Job] = {}
        self._slot = threading.Lock()

    def create(self, name: str) -> Job:
        job = Job(id=uuid.uuid4().hex[:12], name=name)
        self._jobs[job.id] = job
        return job

    def get(self, job_id: str) -> Job | None:
        return self._jobs.get(job_id)

    def all(self) -> list[Job]:
        return sorted(self._jobs.values(), key=lambda job: job.started_at, reverse=True)

    def run(self, job: Job, work: Callable[[], Any]) -> None:
        with self._slot:
            job.status = JobStatus.RUNNING
            job.detail = "reading the document and building the graph"
            try:
                job.result = work()
                job.status, job.detail = JobStatus.DONE, "loaded into the store"
            except Exception as error:
                log.exception("job %s failed", job.id)
                job.status = JobStatus.FAILED
                job.error = f"{type(error).__name__}: {error}"
                job.detail = "failed"
            finally:
                job.finished_at = datetime.now(UTC)
