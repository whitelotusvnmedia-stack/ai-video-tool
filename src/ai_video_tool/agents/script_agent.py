"""Script Agent — splits raw script text into Scene objects with keywords."""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

from ai_video_tool.models import Scene
from ai_video_tool.utils.logger import get_logger

log = get_logger(__name__)

# Sentence terminators (multilingual: ASCII + CJK + Vietnamese-friendly)
_SENT_RE = re.compile(r"(?<=[\.\?!…。！？])\s+|(?<=[\.\?!…。！？])$")
_WORD_RE = re.compile(r"[\w\u00C0-\u024F\u1E00-\u1EFF]+", re.UNICODE)

# Vietnamese/English stopwords for keyword extraction (small but useful set).
_STOPWORDS: set[str] = {
    # English
    "the", "a", "an", "of", "and", "or", "but", "if", "then", "is", "are", "was", "were",
    "be", "been", "being", "to", "from", "in", "on", "at", "by", "for", "with", "as", "that",
    "this", "these", "those", "it", "its", "they", "them", "their", "we", "our", "you", "your",
    "he", "she", "his", "her", "i", "me", "my", "do", "does", "did", "have", "has", "had",
    "will", "would", "should", "could", "can", "may", "might", "not", "no", "yes", "so", "than",
    "about", "into", "over", "under", "between", "after", "before", "through",
    # Vietnamese
    "và", "hoặc", "nhưng", "nếu", "thì", "là", "của", "trong", "ngoài", "trên", "dưới",
    "với", "bằng", "cho", "đến", "từ", "khi", "sau", "trước", "rằng", "này", "đó", "kia",
    "các", "những", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín", "mười",
    "tôi", "bạn", "anh", "chị", "em", "họ", "chúng", "ta", "mình", "nó", "ấy", "vậy", "thế",
    "đã", "đang", "sẽ", "mới", "vẫn", "còn", "chưa", "rồi", "lại", "cũng",
    "có", "không", "được", "bị", "phải", "nên", "cần",
    "rất", "quá", "lắm", "chỉ", "hơn", "kém",
    "vào", "ra", "lên", "xuống", "đi", "về", "tới",
    "lúc", "khoảng", "vừa", "đầu", "cuối",
}
# Note: small set tuned for VI/EN news scripts. Add domain-specific words as needed.


@dataclass
class ScriptOptions:
    """Tunables for sentence splitting / scene grouping."""

    min_words_per_scene: int = 4
    max_words_per_scene: int = 28
    max_chars_per_scene: int = 180
    keywords_per_scene: int = 4


class ScriptAgent:
    """Splits a free-form script into scenes."""

    def __init__(self, options: ScriptOptions | None = None) -> None:
        self.options = options or ScriptOptions()

    # ----- public API ----------------------------------------------------
    def split(self, text: str) -> list[Scene]:
        """Return a list of Scene objects (without assets/audio yet)."""
        sentences = self._split_sentences(text)
        merged = self._merge_short(sentences)
        scenes: list[Scene] = []
        for i, chunk in enumerate(merged, start=1):
            keywords = self._extract_keywords(chunk, k=self.options.keywords_per_scene)
            scenes.append(
                Scene(
                    index=i,
                    text=chunk,
                    keywords=keywords,
                    image_query=" ".join(keywords) or chunk[:60],
                )
            )
        log.info("ScriptAgent: %d scenes from %d chars", len(scenes), len(text))
        return scenes

    # ----- internals -----------------------------------------------------
    def _split_sentences(self, text: str) -> list[str]:
        cleaned = re.sub(r"\s+", " ", text).strip()
        if not cleaned:
            return []
        # Split on terminators while preserving them
        parts = _SENT_RE.split(cleaned)
        # Fall back to comma split for very long unpunctuated chunks
        out: list[str] = []
        for p in parts:
            p = p.strip()
            if not p:
                continue
            if len(p) > self.options.max_chars_per_scene and "," in p:
                out.extend(s.strip() for s in p.split(",") if s.strip())
            else:
                out.append(p)
        return out

    def _merge_short(self, sentences: list[str]) -> list[str]:
        """Greedy merge of short sentences while respecting max thresholds."""
        merged: list[str] = []
        buf = ""
        min_w = self.options.min_words_per_scene
        max_w = self.options.max_words_per_scene
        max_c = self.options.max_chars_per_scene

        def wcount(s: str) -> int:
            return len(_WORD_RE.findall(s))

        for s in sentences:
            if not buf:
                buf = s
                continue
            combined = f"{buf} {s}".strip()
            if (
                wcount(buf) < min_w
                and wcount(combined) <= max_w
                and len(combined) <= max_c
            ):
                buf = combined
            else:
                merged.append(buf)
                buf = s
        if buf:
            merged.append(buf)
        return merged

    def _extract_keywords(self, text: str, k: int = 4) -> list[str]:
        words = _WORD_RE.findall(text.lower())
        filtered = [w for w in words if w not in _STOPWORDS and len(w) > 2]
        if not filtered:
            return []
        counts = Counter(filtered)
        # Sort by (-count, original-position) so frequent + early words win.
        first_pos = {w: i for i, w in enumerate(filtered) if w not in {}}
        ranked = sorted(counts.items(), key=lambda kv: (-kv[1], first_pos.get(kv[0], 1e9)))
        return [w for w, _ in ranked[:k]]
