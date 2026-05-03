"""HTML Scene Agent — Gemini generates a 1080x1920 stylized HTML page per scene.

Mirrors the "B5 — HTML Scene" stage from the reference tool. On AI failure we
fall back to a hand-rolled stylized HTML template so Design mode still produces
output even without an API key.
"""
from __future__ import annotations

import re
from pathlib import Path

from ai_video_tool.agents.gemini_client import GeminiClient, GeminiError
from ai_video_tool.config import AppConfig
from ai_video_tool.models import Scene
from ai_video_tool.utils.logger import get_logger

log = get_logger(__name__)


HTML_SYSTEM_PROMPT = """Bạn là designer chuyên thiết kế cảnh video dạng infographic cho YouTube Shorts/TikTok.
Nhiệm vụ: tạo MỘT trang HTML hoàn chỉnh cho một cảnh video.

YÊU CẦU KỸ THUẬT (BẮT BUỘC):
1. Khung cố định 1080x1920 (vertical 9:16). Đặt body/div chính có width:1080px, height:1920px.
2. HTML phải hoàn chỉnh: bắt đầu bằng <!DOCTYPE html>, có <html>, <head>, <body>, kết thúc bằng </html>.
3. CSS đặt INLINE trong <style> trong <head>. KHÔNG dùng external file/link/script.
4. KHÔNG dùng <img> với URL ngoài (sẽ không tải được). Có thể dùng emoji, SVG inline, gradient, shape CSS.
5. Background tối (đen/navy/gradient tối) để phù hợp dark UI.
6. Text chính: chữ to, in đậm, dễ đọc trên di động. Có thể dùng màu accent (vàng, neon, cam) cho từ khóa.
7. Hiệu ứng CSS animation đơn giản (fade, scale, glow) để cảnh sinh động khi quay.
8. Có thể dùng Google Fonts qua @import nếu cần (ưu tiên: Inter, Bebas Neue, Anton, Roboto).

NỘI DUNG:
- Hiển thị NỔI BẬT phần text chính của cảnh
- Có thể thêm tiêu đề ngắn, biểu tượng, số liệu, biểu đồ đơn giản
- Phong cách hiện đại, gọn gàng, kiểu "AI News" infographic

TRẢ VỀ DUY NHẤT HTML — KHÔNG markdown, không ```, không giải thích thêm.
HTML PHẢI hoàn chỉnh từ <!DOCTYPE html> đến </html>.
"""


class HTMLValidationError(ValueError):
    """Raised when AI-generated HTML is incomplete."""


class HTMLSceneAgent:
    def __init__(
        self,
        config: AppConfig,
        gemini: GeminiClient | None = None,
        max_retries: int = 3,
    ) -> None:
        self.config = config
        self.gemini = gemini
        self.max_retries = max_retries

    # ------------------------------------------------------------------
    def generate_for_scene(self, scene: Scene, out_dir: Path) -> Path:
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / f"scene_{scene.index:03d}.html"

        if self.gemini is None:
            html = self._fallback_template(scene)
            out_path.write_text(html, encoding="utf-8")
            scene.html_path = out_path
            scene.html_ok = True
            log.info("HTMLSceneAgent: scene %d via fallback template", scene.index)
            return out_path

        last_err: Exception | None = None
        for attempt in range(1, self.max_retries + 1):
            try:
                prompt = self._build_prompt(scene)
                raw = self.gemini.generate(prompt=prompt, system=HTML_SYSTEM_PROMPT)
                html = self._clean_html(raw)
                self._validate(html, attempt=attempt)
                out_path.write_text(html, encoding="utf-8")
                scene.html_path = out_path
                scene.html_ok = True
                log.info("HTMLSceneAgent: scene %d OK (attempt %d)", scene.index, attempt)
                return out_path
            except (GeminiError, HTMLValidationError) as exc:
                last_err = exc
                log.warning(
                    "[B5] ⚠ Key #1 lỗi lần %d: %s — thử lại",
                    attempt, exc,
                )

        log.warning(
            "HTMLSceneAgent: scene %d AI failed after %d retries (%s); using fallback",
            scene.index, self.max_retries, last_err,
        )
        html = self._fallback_template(scene)
        out_path.write_text(html, encoding="utf-8")
        scene.html_path = out_path
        scene.html_ok = True  # fallback still counts as ok for the pipeline
        return out_path

    def generate_all(self, scenes: list[Scene], out_dir: Path) -> list[Path]:
        return [self.generate_for_scene(s, out_dir) for s in scenes]

    # ------------------------------------------------------------------
    def _build_prompt(self, scene: Scene) -> str:
        visual = scene.visual_prompt or scene.image_query or scene.text[:80]
        w, h = self.config.video_width, self.config.video_height
        return (
            f"Cảnh số: {scene.index}\n"
            f"Text chính (nói ra): \"{scene.text}\"\n"
            f"Mô tả hình ảnh mong muốn: {visual}\n"
            f"Khung: {w}x{h} (9:16 dọc)\n"
            f"Hãy sinh HTML hoàn chỉnh."
        )

    @staticmethod
    def _clean_html(raw: str) -> str:
        s = raw.strip()
        # Strip ```html fences if present
        s = re.sub(r"^```(?:html)?\s*", "", s)
        s = re.sub(r"\s*```$", "", s)
        return s.strip()

    @staticmethod
    def _validate(html: str, attempt: int = 1) -> None:
        n = len(html)
        if n < 200:
            raise HTMLValidationError(f"HTML quá ngắn ({n} ký tự)")
        if "<html" not in html.lower():
            raise HTMLValidationError(f"HTML thiếu <html> ({n} ký tự)")
        if "</html>" not in html.lower():
            raise HTMLValidationError(f"HTML bị cắt dở ({n} ký tự, thiếu </html>)")
        if "<body" not in html.lower():
            raise HTMLValidationError(f"HTML thiếu <body> ({n} ký tự)")

    # ------------------------------------------------------------------
    def _fallback_template(self, scene: Scene) -> str:
        """Hand-rolled gradient + bold text template — works offline."""
        w, h = self.config.video_width, self.config.video_height
        # Choose accent colour deterministically per scene index
        accents = [
            ("#FACC15", "#1E293B"),  # amber on slate
            ("#22D3EE", "#0F172A"),  # cyan on navy
            ("#A78BFA", "#1E1B4B"),  # violet
            ("#F472B6", "#3B0764"),  # pink
            ("#34D399", "#064E3B"),  # emerald
        ]
        accent, base = accents[(scene.index - 1) % len(accents)]
        text = scene.text.replace("\\", "").replace("<", "&lt;").replace(">", "&gt;")
        # Pull a "headline" — first 4-5 words capitalised
        words = text.split()
        headline = " ".join(words[:5]).upper() if words else ""

        return f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8">
<style>
  @import url('https://fonts.googleapis.com/css2?family=Bebas+Neue&family=Inter:wght@400;700;900&display=swap');
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{
    width: {w}px; height: {h}px; overflow: hidden;
    background: radial-gradient(circle at 30% 20%, {accent}33 0%, {base} 55%, #000 100%);
    font-family: 'Inter', sans-serif; color: #E5E7EB;
    display: flex; flex-direction: column; justify-content: center;
    padding: 120px 80px;
  }}
  .badge {{
    display: inline-block; padding: 12px 28px;
    background: {accent}; color: {base};
    font-family: 'Bebas Neue'; font-size: 42px; letter-spacing: 4px;
    border-radius: 100px; margin-bottom: 40px;
    box-shadow: 0 0 40px {accent}88;
    align-self: flex-start;
    animation: badgeIn 0.8s ease-out;
  }}
  .headline {{
    font-family: 'Bebas Neue'; font-size: 130px; line-height: 1.0;
    color: #FFF; letter-spacing: 2px; margin-bottom: 60px;
    text-shadow: 0 4px 30px {accent}88;
    animation: slideIn 1.1s ease-out;
  }}
  .headline span {{ color: {accent}; }}
  .body {{
    font-size: 56px; font-weight: 700; line-height: 1.35;
    color: #F1F5F9;
    animation: fadeIn 1.4s ease-out;
  }}
  .footer {{
    position: absolute; bottom: 80px; left: 80px;
    font-size: 32px; color: {accent}; letter-spacing: 6px;
    font-weight: 900; text-transform: uppercase;
  }}
  .index {{
    position: absolute; top: 80px; right: 80px;
    font-family: 'Bebas Neue'; font-size: 64px; color: {accent}88;
    letter-spacing: 2px;
  }}
  @keyframes slideIn {{
    from {{ transform: translateX(-100px); opacity: 0; }}
    to   {{ transform: translateX(0); opacity: 1; }}
  }}
  @keyframes badgeIn {{
    from {{ transform: scale(0); opacity: 0; }}
    to   {{ transform: scale(1); opacity: 1; }}
  }}
  @keyframes fadeIn {{
    from {{ opacity: 0; transform: translateY(40px); }}
    to   {{ opacity: 1; transform: translateY(0); }}
  }}
</style>
</head>
<body>
  <div class="index">SCENE / {scene.index:02d}</div>
  <div class="badge">AI NEWS</div>
  <div class="headline"><span>{headline.split()[0] if headline.split() else ''}</span> {' '.join(headline.split()[1:]) if len(headline.split()) > 1 else ''}</div>
  <div class="body">{text}</div>
  <div class="footer">— AI VIDEO TOOL —</div>
</body>
</html>"""
