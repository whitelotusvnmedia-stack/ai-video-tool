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
Standard Pipeline UI

Implements the classic 3-column layout for the Standard Pipeline.
"""

from typing import Any

import streamlit as st

# Import components
from web.components.content_input import (
    render_bgm_section,
    render_branding_section,
    render_content_input,
    render_elevenlabs_section,
    render_karaoke_section,
    render_multi_aspect_section,
    render_subtitle_section,
    render_version_info,
)
from web.components.output_preview import render_output_preview
from web.components.queue_panel import render_queue_panel
from web.components.style_config import render_style_config
from web.i18n import tr
from web.pipelines.base import PipelineUI, register_pipeline_ui


class StandardPipelineUI(PipelineUI):
    """
    UI for the Standard Video Generation Pipeline.
    Implements the classic 3-column layout.
    """
    name = "quick_create"
    icon = "⚡"
    
    @property
    def display_name(self):
        return tr("pipeline.quick_create.name")
    
    @property
    def description(self):
        return tr("pipeline.quick_create.description")
    
    def render(self, ai_video_tool: Any):
        # Three-column layout
        left_col, middle_col, right_col = st.columns([1, 1, 1])
        
        # ====================================================================
        # Left Column: Content Input & BGM
        # ====================================================================
        with left_col:
            # Content input (mode, text, title, n_scenes)
            content_params = render_content_input()
            
            # BGM selection (bgm_path, bgm_volume, bgm_fade_in, bgm_fade_out)
            bgm_params = render_bgm_section()

            # Branding (logo overlay + intro/outro clips)
            branding_params = render_branding_section()

            # Subtitle styling (Phase B)
            subtitle_params = render_subtitle_section()

            # Auto multi-aspect export (Phase B)
            multi_aspect_params = render_multi_aspect_section()

            # Whisper word-level karaoke (Phase C)
            karaoke_params = render_karaoke_section()

            # ElevenLabs voice clone (Phase C)
            elevenlabs_params = render_elevenlabs_section()

            # Project queue (Phase C) — sequential overnight runs
            render_queue_panel(
                enqueue_callback=lambda: _build_queue_payload(
                    st.session_state.get("_last_video_params") or {}
                ),
                runner_callback=_make_queue_runner(ai_video_tool),
            )

            # Version info & GitHub link
            render_version_info()
        
        # ====================================================================
        # Middle Column: Style Configuration
        # ====================================================================
        with middle_col:
            # Style configuration (TTS, template, workflow, etc.)
            style_params = render_style_config(ai_video_tool)
        
        # ====================================================================
        # Right Column: Output Preview
        # ====================================================================
        with right_col:
            # Combine all parameters
            video_params = {
                "pipeline": self.name,
                **content_params,
                **bgm_params,
                **branding_params,
                **subtitle_params,
                **multi_aspect_params,
                **karaoke_params,
                **elevenlabs_params,
                **style_params,
            }
            
            # Stash params so the queue panel can capture the current form
            # state when the user clicks "Add to queue".
            st.session_state["_last_video_params"] = video_params

            # Render output preview (generate button, progress, video preview)
            render_output_preview(ai_video_tool, video_params)


def _build_queue_payload(video_params: dict) -> dict:
    """Convert the live form state into a queue job payload."""
    if not video_params:
        return {}
    title = (video_params.get("title") or "").strip()
    name = title or f"queued_{video_params.get('mode', 'video')}"
    return {
        "name": name,
        "pipeline": video_params.get("pipeline", "standard"),
        "params": dict(video_params),
    }


def _make_queue_runner(ai_video_tool):
    """Create a queue runner callable bound to the active ai_video_tool core.

    The runner converts a ``QueueJob`` into a synchronous render call,
    matching the same ``ai_video_tool.generate_video(**params)`` path that
    the regular Generate button uses.
    """
    import asyncio

    def _runner(job):
        params = dict(job.params or {})
        params.pop("pipeline", None)  # Not a generate_video kwarg
        loop = asyncio.new_event_loop()
        try:
            asyncio.set_event_loop(loop)
            result = loop.run_until_complete(ai_video_tool.generate_video(**params))
        finally:
            loop.close()
        return {
            "output_path": getattr(result, "video_path", None),
        }

    return _runner


# Register self
register_pipeline_ui(StandardPipelineUI)
