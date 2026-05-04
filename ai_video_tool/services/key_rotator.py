# Copyright (C) 2025 AIDC-AI
# Modifications Copyright (C) 2025-2026 WhiteLotus Media
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#     http://www.apache.org/licenses/LICENSE-2.0
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.

"""
LLM API key rotation with cool-down on quota errors.

When several API keys are configured (`llm.api_keys`), the rotator hands them
out in round-robin. If a key returns a 429/quota error, it is parked for a
configurable cool-down (default 60s) and the next key is used. Once every key
has been parked the rotator falls back to the least-recently-failed key so
the caller can still observe the upstream error.
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class _KeyState:
    key: str
    cooldown_until: float = 0.0  # epoch seconds; 0 means available
    fail_count: int = 0


@dataclass
class KeyRotator:
    """Round-robin API key picker with quota-aware cool-down."""

    cooldown_seconds: float = 60.0
    _states: List[_KeyState] = field(default_factory=list)
    _idx: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def set_keys(self, keys: List[str]) -> None:
        """Replace the current key pool. Empty list disables rotation."""
        clean = [k.strip() for k in keys if k and k.strip()]
        with self._lock:
            self._states = [_KeyState(key=k) for k in clean]
            self._idx = 0

    @property
    def has_keys(self) -> bool:
        return bool(self._states)

    @property
    def size(self) -> int:
        return len(self._states)

    def acquire(self) -> Optional[str]:
        """Return the next available key, or the least-recently-cooled
        one if every key is currently parked. Returns None if no keys
        are configured."""
        with self._lock:
            if not self._states:
                return None
            now = time.time()
            n = len(self._states)
            for _ in range(n):
                state = self._states[self._idx]
                self._idx = (self._idx + 1) % n
                if state.cooldown_until <= now:
                    return state.key
            # All keys cooled down -> return the one with the smallest
            # cooldown_until (closest to becoming available).
            soonest = min(self._states, key=lambda s: s.cooldown_until)
            return soonest.key

    def report_quota_error(self, key: str) -> None:
        """Mark `key` as exhausted; cool it down."""
        with self._lock:
            for state in self._states:
                if state.key == key:
                    state.cooldown_until = time.time() + self.cooldown_seconds
                    state.fail_count += 1
                    return

    def status(self) -> List[dict]:
        """Diagnostic snapshot of all keys (key suffix only)."""
        with self._lock:
            now = time.time()
            return [
                {
                    "key_suffix": s.key[-6:] if len(s.key) >= 6 else s.key,
                    "available": s.cooldown_until <= now,
                    "cooldown_remaining": max(0.0, s.cooldown_until - now),
                    "fail_count": s.fail_count,
                }
                for s in self._states
            ]


# Module-level singleton; shared across services so that rotation state
# survives across LLM calls.
llm_key_rotator = KeyRotator()


def is_quota_error(exc: BaseException) -> bool:
    """Heuristic detection of 429 / quota / rate-limit errors across the
    common SDKs (openai, httpx, requests). Looks at status code + message."""
    msg = str(exc).lower()
    indicators = (
        "429",
        "rate limit",
        "rate_limit",
        "quota",
        "exceeded",
        "too many requests",
        "resourceexhausted",
        "resource_exhausted",
        "insufficient_quota",
    )
    if any(ind in msg for ind in indicators):
        return True
    status = getattr(exc, "status_code", None) or getattr(exc, "status", None)
    if status == 429:
        return True
    response = getattr(exc, "response", None)
    if response is not None:
        rstatus = getattr(response, "status_code", None)
        if rstatus == 429:
            return True
    return False
