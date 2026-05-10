# Copyright (C) 2025 AIDC-AI
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#     http://www.apache.org/licenses/LICENSE-2.0
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""
Linear Video Pipeline Base Class

This module defines the template method pattern for linear video generation workflows.
It introduces `PipelineContext` for state management and `LinearVideoPipeline` for
process orchestration.
"""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from loguru import logger

from ai_video_tool.models.progress import ProgressEvent
from ai_video_tool.models.storyboard import Storyboard, StoryboardConfig, VideoGenerationResult
from ai_video_tool.pipelines.base import BasePipeline


@dataclass
class PipelineContext:
    """
    Context object holding the state of a single pipeline execution.
    
    This object is passed between steps in the LinearVideoPipeline lifecycle.
    """
    # === Input ===
    input_text: str
    params: Dict[str, Any]
    progress_callback: Optional[Callable[[ProgressEvent], None]] = None
    
    # === Task State ===
    task_id: Optional[str] = None
    task_dir: Optional[str] = None
    
    # === Content ===
    title: Optional[str] = None
    narrations: List[str] = field(default_factory=list)
    
    # === Visuals ===
    image_prompts: List[Optional[str]] = field(default_factory=list)
    
    # === Configuration & Storyboard ===
    config: Optional[StoryboardConfig] = None
    storyboard: Optional[Storyboard] = None
    
    # === Output ===
    final_video_path: Optional[str] = None
    result: Optional[VideoGenerationResult] = None


class LinearVideoPipeline(BasePipeline):
    """
    Base class for linear video generation pipelines using the Template Method pattern.
    
    This class orchestrates the video generation process into distinct lifecycle steps:
    1. setup_environment
    2. generate_content
    3. determine_title
    4. plan_visuals
    5. initialize_storyboard
    6. produce_assets
    7. post_production
    8. finalize
    
    Subclasses should override specific steps to customize behavior while maintaining
    the overall workflow structure.
    """
    
    async def __call__(
        self,
        text: str,
        progress_callback: Optional[Callable[[ProgressEvent], None]] = None,
        **kwargs
    ) -> VideoGenerationResult:
        """
        Execute the pipeline using the template method.
        """
        # 1. Initialize context
        ctx = PipelineContext(
            input_text=text,
            params=kwargs,
            progress_callback=progress_callback
        )
        
        try:
            # === Phase 1: Preparation ===
            await self.setup_environment(ctx)
            
            # === Phase 2: Content Creation ===
            await self.generate_content(ctx)
            await self.determine_title(ctx)
            
            # === Phase 3: Visual Planning ===
            await self.plan_visuals(ctx)
            await self.initialize_storyboard(ctx)
            
            # === Phase 4: Asset Production ===
            await self.produce_assets(ctx)
            
            # === Phase 5: Post Production ===
            await self.post_production(ctx)
            
            # === Phase 6: Finalization ===
            return await self.finalize(ctx)
            
        except Exception as e:
            await self.handle_exception(ctx, e)
            raise

    # ==================== Lifecycle Methods ====================
    
    async def setup_environment(self, ctx: PipelineContext):
        """Step 1: Setup task directory and environment."""
        pass
        
    async def generate_content(self, ctx: PipelineContext):
        """Step 2: Generate or process script/narrations."""
        pass
        
    async def determine_title(self, ctx: PipelineContext):
        """Step 3: Determine or generate video title."""
        pass
        
    async def plan_visuals(self, ctx: PipelineContext):
        """Step 4: Generate image prompts or visual descriptions."""
        pass
        
    async def initialize_storyboard(self, ctx: PipelineContext):
        """Step 5: Create Storyboard object and frames."""
        pass
        
    async def produce_assets(self, ctx: PipelineContext):
        """Step 6: Generate audio, images, and render frames (Core processing)."""
        pass
        
    async def post_production(self, ctx: PipelineContext):
        """Step 7: Concatenate videos and add BGM."""
        pass

    async def finalize(self, ctx: PipelineContext) -> VideoGenerationResult:
        """Step 8: Create result object and persist metadata."""
        raise NotImplementedError("finalize must be implemented by subclass")

    async def handle_exception(self, ctx: PipelineContext, error: Exception):
        """Default exception handler: log only. Subclasses may override."""
        logger.error(f"Pipeline execution failed: {error}")

    # ---------------------------------------------------------------- helpers
    def apply_branding_post_processing(
        self,
        video_path: str,
        ctx: PipelineContext,
    ) -> str:
        """Convenience wrapper for the standalone branding helper.

        Forwards the storyboard so subtitle burning can build the SRT
        timeline directly from frame durations + narrations.
        """
        return apply_branding_post_processing(
            video_path,
            ctx.params,
            storyboard=ctx.storyboard,
            task_dir=ctx.task_dir,
        )


# ============================================================================
# Standalone branding helper (also used by pipelines not derived from
# LinearVideoPipeline, e.g. CustomPipeline -> BasePipeline).
# ============================================================================
def apply_branding_post_processing(
    video_path: str,
    params: Dict[str, Any],
    *,
    storyboard: Any = None,
    task_dir: Optional[str] = None,
) -> str:
    """Apply optional branding effects (intro/outro, logo overlay, subtitles,
    multi-aspect export).

    Reads optional parameters from ``params``:

    - ``intro_video`` (str): path to a clip prepended to the video.
    - ``outro_video`` (str): path to a clip appended to the video.
    - ``logo_enabled`` (bool): whether to overlay a logo (default False).
    - ``logo_path`` (str): logo image path. Required if ``logo_enabled``.
    - ``logo_position`` (str): one of ``top-left``, ``top-right``,
      ``bottom-left``, ``bottom-right``, ``center``. Default ``bottom-right``.
    - ``logo_size_pct`` (float): logo width as % of video width. Default 12.
    - ``logo_opacity`` (float): 0.0 - 1.0. Default 0.8.
    - ``logo_padding_pct`` (float): edge padding %. Default 3.0.
    - ``subtitles_enabled`` (bool): burn captions onto the video.
    - ``subtitle_font_name`` / ``subtitle_font_size`` / ``subtitle_primary_color``
      / ``subtitle_outline_color`` / ``subtitle_outline`` / ``subtitle_shadow``
      / ``subtitle_bold`` / ``subtitle_alignment`` / ``subtitle_margin_v``: style.
    - ``karaoke_enabled`` (bool): use Whisper word-timestamps + ASS karaoke
      highlight instead of plain SRT (requires faster-whisper or whisper).
    - ``karaoke_model_size`` (str): ``tiny`` / ``base`` / ``small`` / ``medium``.
    - ``karaoke_language`` (str): ISO code (``vi``, ``en``, …) or empty=auto.
    - ``karaoke_highlight_color`` (str): currently-spoken word colour.
    - ``multi_aspect_enabled`` (bool): also export 16:9 + 1:1 alongside main.
    - ``multi_aspect_targets`` (list[str]): subset of ``["9:16","16:9","1:1"]``.

    Returns the path to the post-processed video (may be the same path if
    no branding is applied).
    """
    from ai_video_tool.services.video import VideoService

    intro = params.get("intro_video")
    outro = params.get("outro_video")
    logo_enabled = bool(params.get("logo_enabled", False))
    logo_path = params.get("logo_path")
    subtitles_enabled = bool(params.get("subtitles_enabled", False))
    multi_aspect_enabled = bool(params.get("multi_aspect_enabled", False))

    if not (
        intro
        or outro
        or (logo_enabled and logo_path)
        or subtitles_enabled
        or multi_aspect_enabled
    ):
        return video_path

    video_service = VideoService()
    current = video_path

    # Step 1: intro / outro -----------------------------------------------
    if intro or outro:
        intro_resolved = str(intro) if intro and os.path.exists(intro) else None
        outro_resolved = str(outro) if outro and os.path.exists(outro) else None
        if intro_resolved or outro_resolved:
            tmp_path = str(Path(current).with_name(
                Path(current).stem + "_with_intro_outro.mp4"
            ))
            logger.info(
                f"Applying intro/outro: intro={bool(intro_resolved)} "
                f"outro={bool(outro_resolved)} -> {tmp_path}"
            )
            video_service.prepend_intro_outro(
                main_video=current,
                output=tmp_path,
                intro_video=intro_resolved,
                outro_video=outro_resolved,
            )
            current = tmp_path
        else:
            logger.warning(
                "intro_video / outro_video provided but file(s) not found; skipping"
            )

    # Step 2: logo overlay ------------------------------------------------
    if logo_enabled and logo_path and os.path.exists(logo_path):
        tmp_path = str(Path(current).with_name(
            Path(current).stem + "_with_logo.mp4"
        ))
        logger.info(f"Applying logo overlay: {logo_path} -> {tmp_path}")
        video_service.add_logo_overlay(
            video=current,
            logo_path=str(logo_path),
            output=tmp_path,
            position=params.get("logo_position", "bottom-right"),
            size_pct=float(params.get("logo_size_pct", 12.0)),
            opacity=float(params.get("logo_opacity", 0.8)),
            padding_pct=float(params.get("logo_padding_pct", 3.0)),
        )
        current = tmp_path
    elif logo_enabled and (not logo_path or not os.path.exists(str(logo_path))):
        logger.warning(
            "logo_enabled=True but logo_path missing or not found; skipping overlay"
        )

    # Step 3: subtitle burn-in -------------------------------------------
    if subtitles_enabled:
        if storyboard is None or not getattr(storyboard, "frames", None):
            logger.warning(
                "subtitles_enabled=True but storyboard is empty; skipping subtitles"
            )
        else:
            karaoke_enabled = bool(params.get("karaoke_enabled", False))
            try:
                if karaoke_enabled:
                    current = _burn_karaoke(current, storyboard, params, task_dir)
                else:
                    current = _burn_plain_subtitles(
                        current, storyboard, params, task_dir
                    )
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    f"Subtitle burn failed ({exc}); continuing without burned subs"
                )

    # If branding produced a new file, replace the canonical output path so
    # downstream consumers (HistoryManager, etc.) see the branded video at
    # the original location.
    final_path = current
    if current != video_path:
        try:
            import shutil
            shutil.move(current, video_path)
            logger.info(f"Branded video promoted to canonical path: {video_path}")
            final_path = video_path
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                f"Could not move branded video to canonical path "
                f"({exc}); using {current}"
            )
            final_path = current

    # Step 4: multi-aspect export ----------------------------------------
    if multi_aspect_enabled:
        try:
            targets = params.get(
                "multi_aspect_targets", ["9:16", "16:9", "1:1"]
            )
            background = str(params.get("multi_aspect_background", "blur"))
            base = Path(final_path)
            stem = base.stem
            for aspect in targets:
                slug = aspect.replace(":", "x")
                variant_out = str(base.with_name(f"{stem}_{slug}.mp4"))
                if str(Path(variant_out)) == str(base):
                    # Don't overwrite canonical path when aspect matches.
                    continue
                logger.info(f"Exporting aspect variant {aspect} -> {variant_out}")
                try:
                    video_service.export_aspect_variant(
                        video=final_path,
                        output=variant_out,
                        target_aspect=aspect,
                        background=background,
                    )
                except Exception as variant_exc:  # noqa: BLE001
                    logger.warning(
                        f"Aspect variant {aspect} failed ({variant_exc}); skipping"
                    )
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"Multi-aspect export failed ({exc}); skipping")

    return final_path


def _burn_plain_subtitles(
    current: str,
    storyboard: Any,
    params: Dict[str, Any],
    task_dir: Optional[str],
) -> str:
    """Burn an SRT timeline (one cue per scene) onto ``current``."""
    from ai_video_tool.services.subtitle_service import (
        SubtitleStyle,
        burn_subtitles_for_storyboard,
    )

    style = SubtitleStyle(
        enabled=True,
        font_name=str(params.get("subtitle_font_name", "Arial")),
        font_size=int(params.get("subtitle_font_size", 48)),
        primary_color=str(params.get("subtitle_primary_color", "#FFFFFF")),
        outline_color=str(params.get("subtitle_outline_color", "#000000")),
        back_color=str(params.get("subtitle_back_color", "#000000")),
        outline=float(params.get("subtitle_outline", 2.0)),
        shadow=float(params.get("subtitle_shadow", 1.0)),
        bold=bool(params.get("subtitle_bold", True)),
        alignment=int(params.get("subtitle_alignment", 2)),
        margin_v=int(params.get("subtitle_margin_v", 70)),
    )
    tmp_path = str(Path(current).with_name(
        Path(current).stem + "_with_subs.mp4"
    ))
    srt_dir = task_dir if task_dir else str(Path(current).parent)
    logger.info(f"Burning subtitles -> {tmp_path}")
    burn_subtitles_for_storyboard(
        video_path=current,
        storyboard=storyboard,
        output_path=tmp_path,
        style=style,
        srt_dir=srt_dir,
    )
    return tmp_path


def _burn_karaoke(
    current: str,
    storyboard: Any,
    params: Dict[str, Any],
    task_dir: Optional[str],
) -> str:
    """Run Whisper word-timestamps then burn an ASS karaoke overlay."""
    import shutil
    import subprocess

    from ai_video_tool.services.whisper_service import (
        KaraokeStyle,
        WhisperUnavailable,
        transcribe_storyboard_to_ass,
    )

    if not shutil.which("ffmpeg"):
        raise RuntimeError("FFmpeg is required to burn karaoke")

    # Build (audio, offset) list from storyboard frames.
    audio_offsets = []
    cumulative = 0.0
    for frame in getattr(storyboard, "frames", []) or []:
        audio = getattr(frame, "audio_path", None)
        duration = float(getattr(frame, "duration", 0.0) or 0.0)
        if audio:
            audio_offsets.append((audio, cumulative))
        cumulative += duration

    if not audio_offsets:
        raise RuntimeError("No frame audio paths available for Whisper karaoke")

    karaoke_dir = (
        Path(task_dir) if task_dir else Path(current).parent
    ) / "karaoke"
    karaoke_dir.mkdir(parents=True, exist_ok=True)
    ass_path = karaoke_dir / "karaoke.ass"

    style = KaraokeStyle(
        font_name=str(params.get("subtitle_font_name", "Arial")),
        font_size=int(params.get("subtitle_font_size", 56)),
        primary_color=str(params.get("subtitle_primary_color", "#FFFFFF")),
        highlight_color=str(params.get("karaoke_highlight_color", "#FFE74C")),
        outline_color=str(params.get("subtitle_outline_color", "#000000")),
        outline=float(params.get("subtitle_outline", 2.5)),
        shadow=float(params.get("subtitle_shadow", 1.0)),
        bold=bool(params.get("subtitle_bold", True)),
        alignment=int(params.get("subtitle_alignment", 2)),
        margin_v=int(params.get("subtitle_margin_v", 90)),
    )
    language = str(params.get("karaoke_language", "")).strip() or None
    model_size = str(params.get("karaoke_model_size", "base"))

    try:
        transcribe_storyboard_to_ass(
            audio_offsets=audio_offsets,
            output_ass_path=str(ass_path),
            language=language,
            model_size=model_size,
            style=style,
        )
    except WhisperUnavailable as exc:
        raise RuntimeError(
            "Whisper is not installed; install faster-whisper to enable "
            "karaoke. Falling back to plain subtitles."
        ) from exc

    # Burn the ASS via FFmpeg `ass=` filter (escape paths the same way as
    # subtitle_service does for libavfilter).
    from ai_video_tool.services.subtitle_service import _ffmpeg_escape_path

    output_path = str(Path(current).with_name(
        Path(current).stem + "_karaoke.mp4"
    ))
    vf = f"ass='{_ffmpeg_escape_path(str(ass_path))}'"
    cmd = [
        "ffmpeg", "-y",
        "-i", current,
        "-vf", vf,
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-preset", "medium",
        "-crf", "20",
        "-c:a", "copy",
        output_path,
    ]
    logger.info(f"🎤 Burning karaoke ASS -> {output_path}")
    try:
        subprocess.run(cmd, check=True, capture_output=True)
    except subprocess.CalledProcessError as exc:
        stderr = exc.stderr.decode("utf-8", errors="replace") if exc.stderr else ""
        logger.error(f"FFmpeg karaoke burn failed: {stderr[-2000:]}")
        raise RuntimeError(f"Karaoke burn failed: {stderr[-500:]}") from exc
    return output_path
