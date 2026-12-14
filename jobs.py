"""
jobs.py

Thread-safe in-memory job store for tracking async paper generation jobs.
Each job progresses through a defined state machine:
  pending -> analyzing -> generating -> reviewing -> exporting -> done
                                                               -> failed

Jobs are stored in a dict keyed by a UUID. The store is module-level so it
is shared across all FastAPI request handlers in the same process without
needing an external broker (Redis/Celery) for a single-machine deployment.

For multi-process / multi-worker deployments this would need replacing with
a real persistence layer, but that is out of scope for this project.
"""

from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


class JobStatus(str, Enum):
    PENDING = "pending"
    ANALYZING = "analyzing"
    GENERATING = "generating"
    REVIEWING = "reviewing"
    EXPORTING = "exporting"
    DONE = "done"
    FAILED = "failed"


# Human-readable labels shown in the UI for each status
STATUS_LABELS: dict[JobStatus, str] = {
    JobStatus.PENDING: "Queued",
    JobStatus.ANALYZING: "Analysing Repository",
    JobStatus.GENERATING: "Generating Paper",
    JobStatus.REVIEWING: "Reviewing & Improving",
    JobStatus.EXPORTING: "Exporting Files",
    JobStatus.DONE: "Complete",
    JobStatus.FAILED: "Failed",
}


@dataclass
class ProgressEvent:
    """One entry in the log of what the job has done so far."""
    timestamp: float
    message: str
    step: Optional[str] = None   # e.g. "Abstract", "Introduction"
    current: Optional[int] = None
    total: Optional[int] = None


@dataclass
class Job:
    job_id: str
    status: JobStatus = JobStatus.PENDING
    progress: int = 0                  # 0–100
    current_step: str = ""
    events: list[ProgressEvent] = field(default_factory=list)
    error: Optional[str] = None

    # Inputs stored for reference
    repo_url: str = ""
    journal: str = "IEEE"
    page_length: int = 6

    # Analysis results (set after ANALYZING completes)
    repo_info: Optional[dict] = None   # serialisable subset of RepoMetadata + CodeAnalysis

    # Output file paths (set after EXPORTING completes)
    pdf_path: Optional[str] = None
    tex_path: Optional[str] = None
    diagram_paths: list[str] = field(default_factory=list)

    # Timing
    created_at: float = field(default_factory=time.time)
    started_at: Optional[float] = None
    finished_at: Optional[float] = None

    def log(self, message: str, step: str = "", current: int = 0, total: int = 0) -> None:
        self.events.append(ProgressEvent(
            timestamp=time.time(),
            message=message,
            step=step or None,
            current=current or None,
            total=total or None,
        ))
        if step:
            self.current_step = step

    def to_dict(self) -> dict[str, Any]:
        return {
            "job_id": self.job_id,
            "status": self.status.value,
            "status_label": STATUS_LABELS[self.status],
            "progress": self.progress,
            "current_step": self.current_step,
            "error": self.error,
            "repo_url": self.repo_url,
            "journal": self.journal,
            "page_length": self.page_length,
            "repo_info": self.repo_info,
            "pdf_path": self.pdf_path,
            "tex_path": self.tex_path,
            "diagram_paths": self.diagram_paths,
            "created_at": self.created_at,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "events": [
                {
                    "timestamp": e.timestamp,
                    "message": e.message,
                    "step": e.step,
                    "current": e.current,
                    "total": e.total,
                }
                for e in self.events[-50:]   # cap at last 50 events in API responses
            ],
            # derived helpers for the UI
            "has_pdf": bool(self.pdf_path),
            "has_tex": bool(self.tex_path),
            "duration_seconds": round(self.finished_at - self.started_at, 1)
                if self.finished_at and self.started_at else None,
        }


class JobStore:
    """Thread-safe dict of jobs with a cap on total stored entries."""

    MAX_JOBS = 200   # oldest jobs are evicted once this is exceeded

    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()

    def create(
        self,
        repo_url: str,
        journal: str,
        page_length: int,
    ) -> Job:
        job_id = str(uuid.uuid4())
        job = Job(
            job_id=job_id,
            repo_url=repo_url,
            journal=journal,
            page_length=page_length,
        )
        with self._lock:
            if len(self._jobs) >= self.MAX_JOBS:
                # evict the oldest finished / failed job
                evict = next(
                    (jid for jid, j in self._jobs.items()
                     if j.status in (JobStatus.DONE, JobStatus.FAILED)),
                    None,
                )
                if evict:
                    del self._jobs[evict]
            self._jobs[job_id] = job
        return job

    def get(self, job_id: str) -> Optional[Job]:
        with self._lock:
            return self._jobs.get(job_id)

    def all(self) -> list[Job]:
        with self._lock:
            return sorted(self._jobs.values(), key=lambda j: j.created_at, reverse=True)

    def delete(self, job_id: str) -> bool:
        with self._lock:
            if job_id in self._jobs:
                del self._jobs[job_id]
                return True
            return False

    def stats(self) -> dict[str, int]:
        with self._lock:
            jobs = list(self._jobs.values())
        return {
            "total": len(jobs),
            "done": sum(1 for j in jobs if j.status == JobStatus.DONE),
            "failed": sum(1 for j in jobs if j.status == JobStatus.FAILED),
            "running": sum(1 for j in jobs if j.status not in (
                JobStatus.DONE, JobStatus.FAILED, JobStatus.PENDING
            )),
        }


# Module-level singleton used by api.py
store = JobStore()
