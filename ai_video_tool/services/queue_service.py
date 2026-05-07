# Copyright (C) 2025 WhiteLotus Media
# Licensed under the Apache License, Version 2.0.
"""
Project queue service: persist a list of pending render jobs and execute
them sequentially.

Storage layout (under user's home, see ``QUEUE_DIR_DEFAULT``):

    ~/.ai_video_tool/queue/
        index.json        # ordered list of job dicts (status, params, …)
        <job_id>.json     # full snapshot of one job (for crash recovery)

The runner is intentionally simple — sequential, single-process, file-locked.
It does **not** spawn subprocesses; jobs run inline by calling a registered
runner callable. UI code passes the actual pipeline runner (e.g.
``StandardPipelineUI._run_pipeline``) as a callback when starting the queue.

Phase C goal: queue 5-10 projects to run unattended overnight.
"""

from __future__ import annotations

import json
import os
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from loguru import logger

QUEUE_DIR_DEFAULT = Path.home() / ".ai_video_tool" / "queue"

# ---------------------------------------------------------------------------
# Job statuses
# ---------------------------------------------------------------------------
STATUS_PENDING = "pending"
STATUS_RUNNING = "running"
STATUS_COMPLETED = "completed"
STATUS_FAILED = "failed"
STATUS_CANCELLED = "cancelled"

ALL_STATUSES = (
    STATUS_PENDING,
    STATUS_RUNNING,
    STATUS_COMPLETED,
    STATUS_FAILED,
    STATUS_CANCELLED,
)


@dataclass
class QueueJob:
    """A single queued render job."""

    id: str
    name: str
    pipeline: str
    params: Dict[str, Any]
    status: str = STATUS_PENDING
    created_at: float = field(default_factory=time.time)
    started_at: Optional[float] = None
    finished_at: Optional[float] = None
    error: Optional[str] = None
    output_path: Optional[str] = None
    log_excerpt: Optional[str] = None

    def to_json(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_json(cls, data: Dict[str, Any]) -> "QueueJob":
        # Defensive copy: ignore unknown keys to stay forward-compatible.
        known_fields = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        filtered = {k: v for k, v in data.items() if k in known_fields}
        return cls(**filtered)


class QueueService:
    """Thread-safe, file-backed sequential job queue."""

    def __init__(self, queue_dir: Optional[Path] = None):
        self.queue_dir = Path(queue_dir) if queue_dir else QUEUE_DIR_DEFAULT
        self.queue_dir.mkdir(parents=True, exist_ok=True)
        self.index_path = self.queue_dir / "index.json"

        self._lock = threading.RLock()
        self._jobs: List[QueueJob] = self._load_index()

        # Runner state
        self._runner_thread: Optional[threading.Thread] = None
        self._stop_requested = threading.Event()
        self._cancel_current = threading.Event()
        self._currently_running: Optional[str] = None

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------
    def _load_index(self) -> List[QueueJob]:
        if not self.index_path.exists():
            return []
        try:
            with self.index_path.open("r", encoding="utf-8") as f:
                raw = json.load(f)
            jobs = [QueueJob.from_json(j) for j in raw]
            # Reset any "running" jobs from a crashed previous run back to
            # pending so they retry on next start_runner().
            for job in jobs:
                if job.status == STATUS_RUNNING:
                    logger.warning(
                        f"Queue: job {job.id} was 'running' on load; "
                        f"resetting to pending"
                    )
                    job.status = STATUS_PENDING
                    job.started_at = None
            return jobs
        except (json.JSONDecodeError, OSError, KeyError) as exc:
            logger.error(f"Queue: failed to read index ({exc}); starting empty")
            return []

    def _persist(self):
        with self._lock:
            data = [j.to_json() for j in self._jobs]
            tmp_path = self.index_path.with_suffix(".json.tmp")
            with tmp_path.open("w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, self.index_path)

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------
    def add_job(
        self,
        name: str,
        pipeline: str,
        params: Dict[str, Any],
        job_id: Optional[str] = None,
    ) -> QueueJob:
        """Append a new pending job."""
        with self._lock:
            jid = job_id or f"q_{uuid.uuid4().hex[:10]}"
            if any(j.id == jid for j in self._jobs):
                raise ValueError(f"Job id already exists: {jid}")
            job = QueueJob(
                id=jid,
                name=name,
                pipeline=pipeline,
                params=dict(params or {}),
            )
            self._jobs.append(job)
            self._persist()
            logger.info(f"Queue: added job {jid} ({name}) — pipeline={pipeline}")
            return job

    def remove_job(self, job_id: str) -> bool:
        """Remove a job. Refuses to remove a currently running job."""
        with self._lock:
            for i, job in enumerate(self._jobs):
                if job.id == job_id:
                    if job.status == STATUS_RUNNING:
                        logger.warning(
                            f"Queue: refusing to remove running job {job_id}"
                        )
                        return False
                    del self._jobs[i]
                    self._persist()
                    logger.info(f"Queue: removed job {job_id}")
                    return True
        return False

    def clear_finished(self) -> int:
        """Drop completed / failed / cancelled jobs. Returns count removed."""
        with self._lock:
            terminal = {STATUS_COMPLETED, STATUS_FAILED, STATUS_CANCELLED}
            before = len(self._jobs)
            self._jobs = [j for j in self._jobs if j.status not in terminal]
            removed = before - len(self._jobs)
            if removed:
                self._persist()
                logger.info(f"Queue: cleared {removed} finished jobs")
            return removed

    def move_job(self, job_id: str, direction: int) -> bool:
        """Move a pending job up (-1) or down (+1) one slot."""
        if direction not in (-1, 1):
            return False
        with self._lock:
            ids = [j.id for j in self._jobs]
            if job_id not in ids:
                return False
            idx = ids.index(job_id)
            if self._jobs[idx].status != STATUS_PENDING:
                return False  # Cannot reorder running/finished
            new_idx = idx + direction
            if new_idx < 0 or new_idx >= len(self._jobs):
                return False
            self._jobs[idx], self._jobs[new_idx] = (
                self._jobs[new_idx],
                self._jobs[idx],
            )
            self._persist()
            return True

    def get_jobs(self) -> List[QueueJob]:
        """Snapshot of the queue (safe to iterate without lock)."""
        with self._lock:
            return list(self._jobs)

    def get_job(self, job_id: str) -> Optional[QueueJob]:
        with self._lock:
            for job in self._jobs:
                if job.id == job_id:
                    return job
        return None

    def update_job(self, job_id: str, **fields) -> Optional[QueueJob]:
        """Update arbitrary mutable fields on a job."""
        with self._lock:
            for job in self._jobs:
                if job.id == job_id:
                    for key, value in fields.items():
                        if key in QueueJob.__dataclass_fields__:  # type: ignore[attr-defined]
                            setattr(job, key, value)
                    self._persist()
                    return job
        return None

    # ------------------------------------------------------------------
    # Runner control
    # ------------------------------------------------------------------
    def is_running(self) -> bool:
        return (
            self._runner_thread is not None
            and self._runner_thread.is_alive()
        )

    def currently_running_id(self) -> Optional[str]:
        return self._currently_running

    def start_runner(
        self,
        runner: Callable[[QueueJob], Dict[str, Any]],
        *,
        block: bool = False,
    ) -> bool:
        """Start processing pending jobs sequentially.

        ``runner`` is invoked once per pending job with the QueueJob argument
        and must return a dict with at least ``output_path`` on success or
        raise an exception on failure.

        Args:
            runner: User-supplied callable.
            block: If True, run synchronously in the calling thread.
                   If False (default), spawn a daemon thread and return.

        Returns:
            True if the runner started, False if one is already running.
        """
        with self._lock:
            if self.is_running():
                logger.warning("Queue: runner already active; ignoring start")
                return False
            self._stop_requested.clear()
            self._cancel_current.clear()

            if block:
                self._runner_loop(runner)
                return True

            self._runner_thread = threading.Thread(
                target=self._runner_loop,
                args=(runner,),
                name="ai-video-tool-queue",
                daemon=True,
            )
            self._runner_thread.start()
            return True

    def request_stop(self):
        """Request the runner to stop after the current job finishes."""
        self._stop_requested.set()
        logger.info("Queue: stop requested (current job will finish)")

    def cancel_current(self):
        """Mark the currently running job as cancelled and skip it.

        The user-supplied runner is responsible for periodically checking
        ``cancel_current_event()`` if it wants to stop early; we do not
        forcibly kill threads.
        """
        self._cancel_current.set()
        logger.info("Queue: cancel-current requested")

    def cancel_current_event(self) -> threading.Event:
        """Expose the cancel event so runners can poll it cooperatively."""
        return self._cancel_current

    # ------------------------------------------------------------------
    # Internal loop
    # ------------------------------------------------------------------
    def _runner_loop(self, runner: Callable[[QueueJob], Dict[str, Any]]):
        logger.info("Queue: runner started")
        try:
            while not self._stop_requested.is_set():
                job = self._next_pending()
                if job is None:
                    break

                self._cancel_current.clear()
                with self._lock:
                    self._currently_running = job.id
                    job.status = STATUS_RUNNING
                    job.started_at = time.time()
                    job.error = None
                    self._persist()
                logger.info(f"Queue: ▶ running {job.id} ({job.name})")

                try:
                    result = runner(job) or {}
                    if self._cancel_current.is_set():
                        with self._lock:
                            job.status = STATUS_CANCELLED
                            job.finished_at = time.time()
                            self._persist()
                        logger.warning(f"Queue: ⏹ cancelled {job.id}")
                    else:
                        with self._lock:
                            job.status = STATUS_COMPLETED
                            job.finished_at = time.time()
                            job.output_path = result.get("output_path")
                            self._persist()
                        logger.success(
                            f"Queue: ✅ completed {job.id} -> {job.output_path}"
                        )
                except Exception as exc:  # noqa: BLE001
                    with self._lock:
                        job.status = STATUS_FAILED
                        job.finished_at = time.time()
                        job.error = str(exc)[:1000]
                        self._persist()
                    logger.exception(f"Queue: ❌ failed {job.id}: {exc}")
                finally:
                    with self._lock:
                        self._currently_running = None
        finally:
            logger.info("Queue: runner finished")

    def _next_pending(self) -> Optional[QueueJob]:
        with self._lock:
            for job in self._jobs:
                if job.status == STATUS_PENDING:
                    return job
        return None


# ---------------------------------------------------------------------------
# Module-level singleton (Streamlit-friendly: each session reuses one queue)
# ---------------------------------------------------------------------------
_singleton_lock = threading.Lock()
_singleton: Optional[QueueService] = None


def get_queue_service() -> QueueService:
    """Return a process-wide QueueService singleton."""
    global _singleton
    with _singleton_lock:
        if _singleton is None:
            _singleton = QueueService()
        return _singleton


__all__ = [
    "QueueService",
    "QueueJob",
    "get_queue_service",
    "STATUS_PENDING",
    "STATUS_RUNNING",
    "STATUS_COMPLETED",
    "STATUS_FAILED",
    "STATUS_CANCELLED",
]
