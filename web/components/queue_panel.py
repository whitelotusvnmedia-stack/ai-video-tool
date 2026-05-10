# Copyright (C) 2025 WhiteLotus Media
# Licensed under the Apache License, Version 2.0.
"""
Streamlit panel for the project queue (Phase C).

Renders a sidebar / page section listing all queued render jobs with
status pills (pending / running / completed / failed / cancelled),
controls to add the *current* config as a new job, reorder pending jobs,
and start / stop the runner.

Designed to be safe to call from multiple pages — the underlying
``QueueService`` is a module-level singleton.
"""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any, Dict, Optional

import streamlit as st

from ai_video_tool.services.queue_service import (
    STATUS_CANCELLED,
    STATUS_COMPLETED,
    STATUS_FAILED,
    STATUS_PENDING,
    STATUS_RUNNING,
    QueueJob,
    get_queue_service,
)
from web.i18n.i18n import tr

_STATUS_BADGES = {
    STATUS_PENDING: ("⏳", "queue.status.pending"),
    STATUS_RUNNING: ("▶", "queue.status.running"),
    STATUS_COMPLETED: ("✅", "queue.status.completed"),
    STATUS_FAILED: ("❌", "queue.status.failed"),
    STATUS_CANCELLED: ("⏹", "queue.status.cancelled"),
}


def render_queue_panel(
    *,
    enqueue_callback: Optional[Any] = None,
    runner_callback: Optional[Any] = None,
    key_prefix: str = "queue_",
) -> None:
    """Render the queue panel.

    Args:
        enqueue_callback: Optional zero-arg callable returning a dict
            ``{"name": ..., "pipeline": ..., "params": ...}`` describing
            the *current* form state, used by the "Add to queue" button.
        runner_callback: Optional callable ``(QueueJob) -> dict`` invoked
            once per job by the runner thread. If None, the start button
            is disabled.
        key_prefix: Streamlit widget key prefix.
    """
    service = get_queue_service()
    jobs = service.get_jobs()
    running_id = service.currently_running_id()
    is_active = service.is_running()

    with st.container(border=True):
        st.markdown(f"### {tr('queue.title')}")
        with st.expander(tr("queue.help_title"), expanded=False):
            st.markdown(tr("queue.help_body"))

        # ---------------- Add / Start / Stop controls ------------------
        col1, col2, col3 = st.columns([1, 1, 1])
        with col1:
            add_disabled = enqueue_callback is None
            if st.button(
                tr("queue.add_current"),
                disabled=add_disabled,
                key=f"{key_prefix}add_btn",
                use_container_width=True,
            ):
                try:
                    payload = enqueue_callback() if enqueue_callback else None
                    if payload:
                        service.add_job(
                            name=payload.get("name") or _default_name(),
                            pipeline=payload.get("pipeline", "standard"),
                            params=payload.get("params", {}),
                        )
                        st.success(tr("queue.added"))
                except Exception as exc:  # noqa: BLE001
                    st.error(f"{tr('queue.add_error')}: {exc}")
        with col2:
            start_disabled = (
                runner_callback is None
                or is_active
                or not any(j.status == STATUS_PENDING for j in jobs)
            )
            if st.button(
                tr("queue.start"),
                disabled=start_disabled,
                type="primary",
                key=f"{key_prefix}start_btn",
                use_container_width=True,
            ):
                if runner_callback is not None:
                    if service.start_runner(runner_callback):
                        st.success(tr("queue.started"))
                    else:
                        st.warning(tr("queue.already_running"))
        with col3:
            stop_disabled = not is_active
            if st.button(
                tr("queue.stop"),
                disabled=stop_disabled,
                key=f"{key_prefix}stop_btn",
                use_container_width=True,
            ):
                service.request_stop()
                service.cancel_current()
                st.warning(tr("queue.stop_requested"))

        # ---------------- Status summary ------------------------------
        counts = _count_by_status(jobs)
        st.caption(
            tr(
                "queue.summary",
                pending=counts[STATUS_PENDING],
                running=counts[STATUS_RUNNING],
                completed=counts[STATUS_COMPLETED],
                failed=counts[STATUS_FAILED],
                cancelled=counts[STATUS_CANCELLED],
            )
        )

        if not jobs:
            st.info(tr("queue.empty"))
            return

        # ---------------- Job rows ------------------------------------
        for index, job in enumerate(jobs):
            _render_job_row(
                job,
                index=index,
                running_id=running_id,
                service=service,
                key_prefix=key_prefix,
            )

        # ---------------- Maintenance --------------------------------
        cclear, _ = st.columns([1, 3])
        with cclear:
            if st.button(
                tr("queue.clear_finished"),
                key=f"{key_prefix}clear_btn",
                use_container_width=True,
            ):
                removed = service.clear_finished()
                st.info(
                    tr("queue.cleared_n", n=removed)
                    if removed
                    else tr("queue.nothing_to_clear")
                )


# --------------------------------------------------------------------- helpers


def _render_job_row(
    job: QueueJob,
    *,
    index: int,
    running_id: Optional[str],
    service,
    key_prefix: str,
) -> None:
    badge_emoji, badge_key = _STATUS_BADGES.get(
        job.status, ("•", "queue.status.pending")
    )
    is_running = (job.id == running_id) or (job.status == STATUS_RUNNING)

    border_label = f"#{index + 1}  {badge_emoji}  {job.name}"
    with st.container(border=True):
        c1, c2, c3 = st.columns([3, 2, 1])
        with c1:
            st.markdown(f"**{border_label}**")
            st.caption(
                f"`{job.id}`  •  {tr(badge_key)}  •  "
                f"pipeline=`{job.pipeline}`"
            )
            if job.error:
                st.error(f"{tr('queue.error')}: {job.error[:300]}")
            elif job.output_path:
                st.caption(f"{tr('queue.output')}: `{job.output_path}`")
        with c2:
            st.caption(_format_time_summary(job))
        with c3:
            disabled = is_running or job.status == STATUS_RUNNING
            if st.button(
                "🗑",
                key=f"{key_prefix}rm_{job.id}",
                disabled=disabled,
                help=tr("queue.remove_help"),
                use_container_width=True,
            ):
                service.remove_job(job.id)
                st.rerun()
            if job.status == STATUS_PENDING:
                up, down = st.columns(2)
                with up:
                    if st.button(
                        "↑",
                        key=f"{key_prefix}up_{job.id}",
                        disabled=index == 0,
                        use_container_width=True,
                    ):
                        if service.move_job(job.id, -1):
                            st.rerun()
                with down:
                    if st.button(
                        "↓",
                        key=f"{key_prefix}down_{job.id}",
                        use_container_width=True,
                    ):
                        if service.move_job(job.id, 1):
                            st.rerun()


def _format_time_summary(job: QueueJob) -> str:
    parts = []
    parts.append(f"📅 {_fmt(job.created_at)}")
    if job.started_at:
        parts.append(f"▶ {_fmt(job.started_at)}")
    if job.finished_at:
        parts.append(f"⏹ {_fmt(job.finished_at)}")
        if job.started_at:
            elapsed = max(0.0, job.finished_at - job.started_at)
            parts.append(f"⏱ {int(elapsed)}s")
    return "\n".join(parts)


def _fmt(ts: float) -> str:
    return datetime.fromtimestamp(ts).strftime("%H:%M:%S")


def _count_by_status(jobs) -> Dict[str, int]:
    counts: Dict[str, int] = {s: 0 for s in _STATUS_BADGES}
    for j in jobs:
        counts[j.status] = counts.get(j.status, 0) + 1
    return counts


def _default_name() -> str:
    return f"queued_{time.strftime('%Y%m%d_%H%M%S')}"


__all__ = ["render_queue_panel"]
