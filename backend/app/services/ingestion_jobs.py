from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import Enum
from threading import Lock
from typing import Any


class JobStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class IngestionJob:
    job_id: str
    policy_id: str
    filename: str
    s3_key: str
    uploaded_by: str
    status: JobStatus = JobStatus.PENDING
    pipeline_steps: list[str] = field(default_factory=list)
    chunk_count: int = 0
    error: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def to_dict(self) -> dict[str, Any]:
        return {
            "job_id": self.job_id,
            "policy_id": self.policy_id,
            "filename": self.filename,
            "s3_key": self.s3_key,
            "uploaded_by": self.uploaded_by,
            "status": self.status.value,
            "pipeline_steps": self.pipeline_steps,
            "chunk_count": self.chunk_count,
            "error": self.error,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }


_lock = Lock()
_jobs: dict[str, IngestionJob] = {}


def create_job(*, job_id: str, policy_id: str, filename: str, s3_key: str, uploaded_by: str) -> IngestionJob:
    job = IngestionJob(
        job_id=job_id,
        policy_id=policy_id,
        filename=filename,
        s3_key=s3_key,
        uploaded_by=uploaded_by,
    )
    with _lock:
        _jobs[job_id] = job
    return job


def get_job(job_id: str) -> IngestionJob | None:
    with _lock:
        return _jobs.get(job_id)


def update_job(job_id: str, **changes: Any) -> IngestionJob | None:
    with _lock:
        job = _jobs.get(job_id)
        if job is None:
            return None
        for key, value in changes.items():
            setattr(job, key, value)
        job.updated_at = datetime.now(UTC)
        return job
