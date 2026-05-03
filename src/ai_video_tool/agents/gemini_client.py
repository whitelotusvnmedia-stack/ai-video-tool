"""Gemini wrapper with multi-key rotation + retry, mirroring the demo tool.

If the user supplies several API keys (one per line in the AI Setting dialog),
the client will:
- Try each key in turn for a single call
- On rate-limit / quota errors, mark the key cooled-down and rotate to the next
- Bubble a clean error only after every key has been tried max_retries times
"""
from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from ai_video_tool.utils.logger import get_logger

log = get_logger(__name__)

LogFn = Callable[[str, str], None]  # (level, message) -> None  (level: "info","warn","error")


class GeminiError(RuntimeError):
    """Raised when every Gemini key has been exhausted or the SDK errors out."""


# Keywords used to detect quota/rate-limit errors that should trigger rotation.
_QUOTA_HINTS = (
    "429",
    "quota",
    "rate limit",
    "rate_limit",
    "exceeded",
    "exhausted",
    "resource_exhausted",
)


def _looks_like_quota_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(h in msg for h in _QUOTA_HINTS)


@dataclass
class GeminiConfig:
    """Configuration for GeminiClient.

    `api_keys` takes precedence over `api_key`. Provide a list of keys to enable
    rotation; provide a single key (via either field) for the single-key flow.
    """

    api_key: str = ""
    api_keys: list[str] = field(default_factory=list)
    model: str = "gemini-flash-latest"
    temperature: float = 0.7
    max_output_tokens: int = 8192
    max_retries_per_key: int = 2
    retry_backoff: float = 2.0
    cooldown_seconds: float = 60.0  # how long a quota-failed key is parked

    def all_keys(self) -> list[str]:
        keys = [k.strip() for k in (self.api_keys or []) if k and k.strip()]
        if self.api_key and self.api_key.strip() and self.api_key.strip() not in keys:
            keys.insert(0, self.api_key.strip())
        return keys


class GeminiClient:
    def __init__(self, config: GeminiConfig, log_fn: LogFn | None = None) -> None:
        keys = config.all_keys()
        if not keys:
            raise GeminiError("Cần ít nhất 1 GEMINI_API_KEY")
        try:
            import google.generativeai as genai  # type: ignore[import-not-found]
        except ImportError as exc:  # pragma: no cover
            raise GeminiError(
                "google-generativeai SDK chưa cài. Chạy: pip install google-generativeai"
            ) from exc

        self._genai = genai
        self.config = config
        self._keys = keys
        self._cooldowns: dict[str, float] = {}  # key -> epoch timestamp until
        self._idx = 0
        self._lock = threading.Lock()
        self.log_fn: LogFn = log_fn or (lambda level, msg: None)

    # ------------------------------------------------------------------
    @property
    def num_keys(self) -> int:
        return len(self._keys)

    # ------------------------------------------------------------------
    def _next_key(self) -> tuple[int, str]:
        """Round-robin pick the next non-cooled-down key. Returns (idx, key)."""
        with self._lock:
            now = time.time()
            for _ in range(len(self._keys)):
                idx = self._idx % len(self._keys)
                self._idx += 1
                key = self._keys[idx]
                cd = self._cooldowns.get(key, 0)
                if cd <= now:
                    return idx, key
            # All keys are cooling down — pick the soonest one
            soonest = min(self._cooldowns.items(), key=lambda x: x[1])
            return self._keys.index(soonest[0]), soonest[0]

    # ------------------------------------------------------------------
    def _make_model(self, api_key: str):  # noqa: ANN401
        self._genai.configure(api_key=api_key)
        return self._genai.GenerativeModel(self.config.model)

    # ------------------------------------------------------------------
    def generate(self, prompt: str, *, system: str | None = None) -> str:
        """Send a prompt; rotate keys on quota errors. Returns raw text."""
        cfg = {
            "temperature": self.config.temperature,
            "max_output_tokens": self.config.max_output_tokens,
        }
        full_prompt = f"{system}\n\n{prompt}" if system else prompt

        last_err: Exception | None = None
        # Try each key up to max_retries_per_key times
        attempts_total = max(1, self.num_keys * self.config.max_retries_per_key)
        for attempt in range(1, attempts_total + 1):
            idx, key = self._next_key()
            try:
                model = self._make_model(key)
                resp = model.generate_content(full_prompt, generation_config=cfg)
                text = (resp.text or "").strip()
                if not text:
                    raise GeminiError("Gemini trả về rỗng")
                if attempt > 1:
                    self.log_fn("info", f"Gemini thành công với key #{idx + 1} (lần {attempt})")
                return text
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                if _looks_like_quota_error(exc):
                    cooldown_until = time.time() + self.config.cooldown_seconds
                    with self._lock:
                        self._cooldowns[key] = cooldown_until
                    self.log_fn(
                        "warn",
                        f"Key #{idx + 1} hết quota (lần {attempt}), "
                        f"chuyển sang key khác — {exc}",
                    )
                else:
                    wait = self.config.retry_backoff
                    self.log_fn(
                        "warn",
                        f"Key #{idx + 1} lỗi lần {attempt}: {exc} — thử lại sau {wait:.1f}s",
                    )
                    time.sleep(wait)
        raise GeminiError(
            f"Gemini thất bại sau {attempts_total} lần thử trên {self.num_keys} key: {last_err}"
        )
