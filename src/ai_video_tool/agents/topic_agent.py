"""Topic Agent — turns a free-form video topic into a JSON kịch bản via Gemini.

If the input is already valid JSON, it is parsed directly (manual mode).
Otherwise, Gemini is asked to draft a multi-scene script.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from ai_video_tool.agents.gemini_client import GeminiClient
from ai_video_tool.agents.script_agent import ScriptAgent, ScriptOptions
from ai_video_tool.models import Scene
from ai_video_tool.utils.logger import get_logger

log = get_logger(__name__)


@dataclass
class TopicOptions:
    target_total_seconds: int = 30
    seconds_per_scene: int = 5
    language: str = "vi"
    style: str = "tin tức ngắn gọn, dễ đọc, hấp dẫn"


SYSTEM_PROMPT = """Bạn là biên tập viên chuyên viết kịch bản video YouTube Shorts/TikTok 9:16.
Nhiệm vụ: nhận một CHỦ ĐỀ và viết một kịch bản chia thành nhiều CẢNH (scene).
Trả về DUY NHẤT một mảng JSON hợp lệ (không markdown, không giải thích).

Mỗi phần tử có dạng:
{
  "scene": <int, 1-based>,
  "text": "<câu thoại đọc ra trong cảnh, 1-2 câu, tiếng {LANG}>",
  "visual_prompt": "<mô tả hình ảnh/animation cho cảnh này, dùng cho AI sinh HTML>",
  "duration": <int, giây>
}

Yêu cầu:
- Tổng thời lượng khoảng {TOTAL}s, mỗi cảnh khoảng {PER}s
- Văn phong: {STYLE}
- Cảnh đầu phải HOOK (gây tò mò), cảnh cuối có CTA hoặc kết thúc gọn
- KHÔNG dùng dấu hashtag, emoji, hay markdown trong "text"
- Trả về CHỈ JSON, bắt đầu bằng [ và kết thúc bằng ]
"""


class TopicAgent:
    """Detects JSON vs topic; routes to ScriptAgent or Gemini accordingly."""

    def __init__(
        self,
        gemini: GeminiClient | None = None,
        options: TopicOptions | None = None,
    ) -> None:
        self.gemini = gemini
        self.options = options or TopicOptions()

    # ------------------------------------------------------------------
    @staticmethod
    def looks_like_json(text: str) -> bool:
        s = text.strip()
        return s.startswith("[") and s.rstrip().endswith("]")

    # ------------------------------------------------------------------
    def expand(self, raw_input: str) -> list[Scene]:
        """Return a list of Scene objects from the raw input text."""
        s = raw_input.strip()
        if self.looks_like_json(s):
            return self._from_json(s)
        if self.gemini is not None:
            try:
                return self._from_topic_via_gemini(s)
            except Exception as exc:  # noqa: BLE001
                log.warning("Gemini topic expansion failed (%s); falling back to plain split", exc)
        # Fallback: treat as plain script and use ScriptAgent
        return ScriptAgent(ScriptOptions()).split(s)

    # ------------------------------------------------------------------
    def _from_json(self, payload: str) -> list[Scene]:
        try:
            data = json.loads(payload)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Input looked like JSON but failed to parse: {exc}") from exc
        if not isinstance(data, list):
            raise ValueError("JSON kịch bản must be a list")
        return self._scenes_from_dicts(data)

    def _from_topic_via_gemini(self, topic: str) -> list[Scene]:
        opts = self.options
        sys_prompt = (
            SYSTEM_PROMPT
            .replace("{LANG}", opts.language)
            .replace("{TOTAL}", str(opts.target_total_seconds))
            .replace("{PER}", str(opts.seconds_per_scene))
            .replace("{STYLE}", opts.style)
        )
        assert self.gemini is not None
        text = self.gemini.generate(prompt=f"CHỦ ĐỀ: {topic}", system=sys_prompt)
        json_block = self._extract_json(text)
        data = json.loads(json_block)
        return self._scenes_from_dicts(data)

    @staticmethod
    def _extract_json(text: str) -> str:
        """Pull the first [...] block out of a response, even if wrapped in fences."""
        # Strip ```json fences if present
        cleaned = re.sub(r"```(?:json)?", "", text).strip("` \n")
        # Find first [...]
        m = re.search(r"\[.*\]", cleaned, re.DOTALL)
        if not m:
            raise ValueError(f"No JSON array found in Gemini response: {text[:200]}")
        return m.group(0)

    @staticmethod
    def _scenes_from_dicts(data: list[dict[str, Any]]) -> list[Scene]:
        out: list[Scene] = []
        for i, item in enumerate(data, start=1):
            if not isinstance(item, dict):
                continue
            text = (item.get("text") or "").strip()
            if not text:
                continue
            scene = Scene(
                index=int(item.get("scene", i)),
                text=text,
                image_query=str(item.get("visual_prompt") or text[:60]),
            )
            # Use the visual_prompt as a hint via keywords too
            scene.keywords = re.findall(r"[\w\u00C0-\u024F\u1E00-\u1EFF]+", scene.image_query)[:6]
            d = item.get("duration")
            if isinstance(d, (int, float)) and d > 0:
                scene.duration = float(d)
            out.append(scene)
        if not out:
            raise ValueError("Gemini/JSON produced no usable scenes")
        # Re-index sequentially
        for i, s in enumerate(out, start=1):
            s.index = i
        return out
