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
from typing import Optional, List, Dict, Any, Callable
from loguru import logger

from ai_video_tool.pipelines.base import BasePipeline
from ai_video_tool.models.storyboard import (
    Storyboard,
    VideoGenerationResult,
    StoryboardConfig
)
from ai_video_tool.models.progress import ProgressEvent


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

    # ---------------------------------------------------------------- helpers
    def apply_branding_post_processing(
        self,
        video_path: str,
        ctx: PipelineContext,
    ) -> str:
        """Convenience wrapper for the standalone branding helper."""
        return apply_branding_post_processing(video_path, ctx.params)


# ============================================================================
# Standalone branding helper (also used by pipelines not derived from
# LinearVideoPipeline, e.g. CustomPipeline -> BasePipeline).
# ============================================================================
def apply_branding_post_processing(
    video_path: str,
    params: Dict[str, Any],
) -> str:
    """Apply optional branding effects (intro/outro, logo overlay).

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

    Returns the path to the post-processed video (may be the same path if
    no branding is applied).
    """
    from ai_video_tool.services.video import VideoService

    intro = params.get("intro_video")
    outro = params.get("outro_video")
    logo_enabled = bool(params.get("logo_enabled", False))
    logo_path = params.get("logo_path")

    if not (intro or outro or (logo_enabled and logo_path)):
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

    # If branding produced a new file, replace the canonical output path so
    # downstream consumers (HistoryManager, etc.) see the branded video at
    # the original location.
    if current != video_path:
        try:
            import shutil
            shutil.move(current, video_path)
            logger.info(f"Branded video promoted to canonical path: {video_path}")
            return video_path
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                f"Could not move branded video to canonical path "
                f"({exc}); using {current}"
            )
            return current
    return current
        
    async def finalize(self, ctx: PipelineContext) -> VideoGenerationResult:
        """Step 8: Create result object and persist metadata."""
        raise NotImplementedError("finalize must be implemented by subclass")

    async def handle_exception(self, ctx: PipelineContext, error: Exception):
        """Handle exceptions during pipeline execution."""
        logger.error(f"Pipeline execution failed: {error}")
