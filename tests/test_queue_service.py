# Copyright (C) 2025 WhiteLotus Media
# Licensed under the Apache License, Version 2.0.
"""Unit tests for the QueueService project queue."""

from __future__ import annotations

import json
import time

import pytest

from ai_video_tool.services.queue_service import (
    STATUS_CANCELLED,
    STATUS_COMPLETED,
    STATUS_FAILED,
    STATUS_PENDING,
    STATUS_RUNNING,
    QueueJob,
    QueueService,
)


@pytest.fixture()
def queue(tmp_path):
    return QueueService(queue_dir=tmp_path)


# ---------------------------------------------------------------------------
# add / remove / move / clear
# ---------------------------------------------------------------------------
def test_add_job_appends_pending(queue):
    job = queue.add_job("first", "standard", {"text": "hello"})
    assert job.status == STATUS_PENDING
    assert job.name == "first"
    assert job.params == {"text": "hello"}
    jobs = queue.get_jobs()
    assert len(jobs) == 1


def test_add_job_persists_to_index(queue, tmp_path):
    queue.add_job("first", "standard", {"text": "hello"})
    raw = json.loads((tmp_path / "index.json").read_text(encoding="utf-8"))
    assert isinstance(raw, list) and raw[0]["name"] == "first"


def test_add_job_rejects_duplicate_id(queue):
    queue.add_job("a", "standard", {}, job_id="x")
    with pytest.raises(ValueError):
        queue.add_job("b", "standard", {}, job_id="x")


def test_remove_job_drops_pending(queue):
    job = queue.add_job("removable", "standard", {})
    assert queue.remove_job(job.id) is True
    assert queue.get_jobs() == []


def test_remove_job_refuses_running(queue):
    job = queue.add_job("running", "standard", {})
    queue.update_job(job.id, status=STATUS_RUNNING)
    assert queue.remove_job(job.id) is False
    assert len(queue.get_jobs()) == 1


def test_clear_finished_removes_terminal_only(queue):
    a = queue.add_job("a", "standard", {})
    b = queue.add_job("b", "standard", {})
    c = queue.add_job("c", "standard", {})
    queue.update_job(a.id, status=STATUS_COMPLETED)
    queue.update_job(b.id, status=STATUS_FAILED)
    # c stays pending
    removed = queue.clear_finished()
    assert removed == 2
    remaining = [j.id for j in queue.get_jobs()]
    assert remaining == [c.id]


def test_move_job_up_and_down(queue):
    a = queue.add_job("a", "standard", {})
    b = queue.add_job("b", "standard", {})
    c = queue.add_job("c", "standard", {})
    # Move c up twice -> should become first
    assert queue.move_job(c.id, -1) is True
    assert queue.move_job(c.id, -1) is True
    order = [j.id for j in queue.get_jobs()]
    assert order == [c.id, a.id, b.id]
    # Top item cannot move further up
    assert queue.move_job(c.id, -1) is False


def test_move_job_refuses_for_running(queue):
    job = queue.add_job("a", "standard", {})
    queue.add_job("b", "standard", {})
    queue.update_job(job.id, status=STATUS_RUNNING)
    assert queue.move_job(job.id, 1) is False


# ---------------------------------------------------------------------------
# Persistence + reload
# ---------------------------------------------------------------------------
def test_reload_from_disk_resets_orphaned_running_to_pending(tmp_path):
    q1 = QueueService(queue_dir=tmp_path)
    job = q1.add_job("crashy", "standard", {})
    q1.update_job(job.id, status=STATUS_RUNNING, started_at=time.time())

    q2 = QueueService(queue_dir=tmp_path)
    reloaded = q2.get_job(job.id)
    assert reloaded is not None
    assert reloaded.status == STATUS_PENDING
    assert reloaded.started_at is None


def test_reload_preserves_terminal_status(tmp_path):
    q1 = QueueService(queue_dir=tmp_path)
    job = q1.add_job("done", "standard", {})
    q1.update_job(
        job.id,
        status=STATUS_COMPLETED,
        finished_at=time.time(),
        output_path="/tmp/out.mp4",
    )

    q2 = QueueService(queue_dir=tmp_path)
    reloaded = q2.get_job(job.id)
    assert reloaded is not None
    assert reloaded.status == STATUS_COMPLETED
    assert reloaded.output_path == "/tmp/out.mp4"


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------
def test_runner_processes_pending_in_order(queue):
    seen = []

    def runner(job: QueueJob):
        seen.append(job.id)
        return {"output_path": f"/tmp/{job.id}.mp4"}

    a = queue.add_job("a", "standard", {})
    b = queue.add_job("b", "standard", {})
    c = queue.add_job("c", "standard", {})

    queue.start_runner(runner, block=True)

    assert seen == [a.id, b.id, c.id]
    statuses = {j.id: j.status for j in queue.get_jobs()}
    assert all(s == STATUS_COMPLETED for s in statuses.values())
    assert queue.get_job(a.id).output_path == f"/tmp/{a.id}.mp4"


def test_runner_marks_failed_when_callback_raises(queue):
    def runner(job: QueueJob):
        raise RuntimeError("boom for " + job.id)

    job = queue.add_job("a", "standard", {})
    queue.start_runner(runner, block=True)
    after = queue.get_job(job.id)
    assert after is not None
    assert after.status == STATUS_FAILED
    assert "boom" in (after.error or "")


def test_runner_respects_cancel_current(queue):
    def runner(job: QueueJob):
        # Cooperative cancellation: simulate the runner polling.
        queue.cancel_current()
        return {"output_path": "/tmp/whatever.mp4"}

    job = queue.add_job("a", "standard", {})
    queue.start_runner(runner, block=True)
    after = queue.get_job(job.id)
    assert after is not None
    assert after.status == STATUS_CANCELLED


def test_runner_skips_when_no_pending_jobs(queue):
    queue.start_runner(lambda job: {}, block=True)
    # Nothing crashed, no jobs added.
    assert queue.get_jobs() == []


def test_runner_double_start_returns_false(queue, monkeypatch):
    """Cannot start a second runner while one is already active."""
    import threading

    barrier = threading.Event()

    def slow_runner(job: QueueJob):
        barrier.wait(timeout=2.0)
        return {}

    queue.add_job("a", "standard", {})
    queue.start_runner(slow_runner, block=False)
    # Try a second start before the first finishes
    second = queue.start_runner(slow_runner, block=False)
    assert second is False
    barrier.set()
