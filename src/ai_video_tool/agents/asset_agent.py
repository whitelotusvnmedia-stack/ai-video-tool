"""Asset Agent — fetches a still image per scene (Pexels, local, or placeholder)."""
from __future__ import annotations

import io
import random
from pathlib import Path

import requests

from ai_video_tool.config import AppConfig
from ai_video_tool.models import Scene
from ai_video_tool.utils.logger import get_logger

log = get_logger(__name__)


class AssetAgent:
    """Resolves a single image per scene using Pexels (preferred) with fallbacks."""

    PEXELS_SEARCH_URL = "https://api.pexels.com/v1/search"
    UNSPLASH_SOURCE = "https://source.unsplash.com/1080x1920/?{query}"
    PLACEHOLDER_COLORS = [
        (30, 41, 59),     # slate-800
        (15, 23, 42),     # slate-900
        (76, 29, 149),    # purple-900
        (124, 58, 237),   # violet-600
        (239, 68, 68),    # red-500
        (217, 119, 6),    # amber-600
        (5, 150, 105),    # emerald-600
    ]

    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self._session = requests.Session()
        self._used_ids: set[int] = set()

    # -------------------------------------------------------------------
    def fetch_for_scene(self, scene: Scene, out_dir: Path) -> Path:
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / f"scene_{scene.index:03d}.jpg"
        provider = self.config.image_provider.lower()

        try:
            if provider == "pexels" and self.config.has_pexels():
                self._fetch_pexels(scene, out_path)
            elif provider == "local":
                self._fetch_local(scene, out_path)
            elif provider == "unsplash":
                self._fetch_unsplash(scene, out_path)
            else:
                # No key / unknown provider — try Pexels-key-less? No, fall through.
                self._fetch_placeholder(scene, out_path)
        except Exception as exc:  # noqa: BLE001
            log.warning("Asset fetch failed for scene %d (%s); using placeholder", scene.index, exc)
            self._fetch_placeholder(scene, out_path)

        scene.image_path = out_path
        return out_path

    def fetch_all(self, scenes: list[Scene], out_dir: Path) -> list[Path]:
        return [self.fetch_for_scene(s, out_dir) for s in scenes]

    # -------------------------------------------------------------------
    def _fetch_pexels(self, scene: Scene, out_path: Path) -> None:
        query = scene.image_query or scene.text[:60]
        headers = {"Authorization": self.config.pexels_api_key}
        params = {
            "query": query,
            "per_page": 15,
            "orientation": "portrait",
            "size": "large",
        }
        resp = self._session.get(
            self.PEXELS_SEARCH_URL, headers=headers, params=params, timeout=20
        )
        resp.raise_for_status()
        data = resp.json()
        photos = data.get("photos") or []
        # Prefer photos we haven't used yet for variety
        photos.sort(key=lambda p: 1 if p.get("id") in self._used_ids else 0)
        if not photos:
            raise RuntimeError(f"Pexels returned no results for {query!r}")
        chosen = photos[0]
        self._used_ids.add(chosen.get("id", 0))
        src = chosen["src"].get("portrait") or chosen["src"]["large"]
        img_resp = self._session.get(src, timeout=30)
        img_resp.raise_for_status()
        out_path.write_bytes(img_resp.content)
        log.info("Pexels scene %d: %r -> %s", scene.index, query, chosen.get("url", ""))

    def _fetch_unsplash(self, scene: Scene, out_path: Path) -> None:
        query = (scene.image_query or scene.text[:60]).replace(" ", ",")
        url = self.UNSPLASH_SOURCE.format(query=query)
        resp = self._session.get(url, timeout=30, allow_redirects=True)
        resp.raise_for_status()
        out_path.write_bytes(resp.content)

    def _fetch_local(self, scene: Scene, out_path: Path) -> None:
        directory = Path(self.config.local_image_dir or ".").expanduser()
        if not directory.is_dir():
            raise FileNotFoundError(f"LOCAL_IMAGE_DIR not found: {directory}")
        candidates = [
            p for p in directory.iterdir()
            if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}
        ]
        if not candidates:
            raise FileNotFoundError(f"No images in {directory}")
        # Round-robin by scene index so output is deterministic given the same dir.
        chosen = candidates[(scene.index - 1) % len(candidates)]
        out_path.write_bytes(chosen.read_bytes())

    def _fetch_placeholder(self, scene: Scene, out_path: Path) -> None:
        """Generate a coloured placeholder with the scene text overlaid."""
        from PIL import Image, ImageDraw, ImageFont

        w, h = self.config.video_width, self.config.video_height
        bg = random.choice(self.PLACEHOLDER_COLORS)
        img = Image.new("RGB", (w, h), bg)
        draw = ImageDraw.Draw(img)

        # Try DejaVu Sans (commonly available on Linux); fall back to default bitmap font.
        font: ImageFont.ImageFont
        try:
            font = ImageFont.truetype("DejaVuSans-Bold.ttf", 56)
        except OSError:
            font = ImageFont.load_default()

        # Word-wrap the scene text
        text = scene.text
        words = text.split()
        lines: list[str] = []
        cur = ""
        max_w = w - 160
        for word in words:
            trial = f"{cur} {word}".strip()
            bbox = draw.textbbox((0, 0), trial, font=font)
            if bbox[2] - bbox[0] > max_w and cur:
                lines.append(cur)
                cur = word
            else:
                cur = trial
        if cur:
            lines.append(cur)

        # Draw centred
        line_h = 70
        total_h = line_h * len(lines)
        y = (h - total_h) // 2
        for line in lines:
            bbox = draw.textbbox((0, 0), line, font=font)
            x = (w - (bbox[2] - bbox[0])) // 2
            draw.text((x, y), line, fill=(255, 255, 255), font=font)
            y += line_h

        # Convert to JPG via memory buffer to mirror downloaded format.
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=88)
        out_path.write_bytes(buf.getvalue())
        log.info("Placeholder image generated for scene %d", scene.index)
