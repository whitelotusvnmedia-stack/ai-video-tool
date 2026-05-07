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
Content input components for web UI (left column)
"""

import streamlit as st

from web.i18n import tr
from web.utils.async_helpers import get_project_version


def render_content_input():
    """Render content input section (left column) with batch support"""
    with st.container(border=True):
        st.markdown(f"**{tr('section.content_input')}**")
        
        # ====================================================================
        # Step 1: Batch mode toggle (highest priority)
        # ====================================================================
        batch_mode = st.checkbox(
            tr("batch.mode_label"),
            value=False,
            help=tr("batch.mode_help")
        )
        
        if not batch_mode:
            # ================================================================
            # Single task mode (original logic, unchanged)
            # ================================================================
            # Processing mode selection
            mode = st.radio(
                "Processing Mode",
                ["generate", "fixed"],
                horizontal=True,
                format_func=lambda x: tr(f"mode.{x}"),
                label_visibility="collapsed"
            )
            
            # Text input (unified for both modes)
            text_placeholder = tr("input.topic_placeholder") if mode == "generate" else tr("input.content_placeholder")
            text_height = 120 if mode == "generate" else 200
            text_help = tr("input.text_help_generate") if mode == "generate" else tr("input.text_help_fixed")
            
            text = st.text_area(
                tr("input.text"),
                placeholder=text_placeholder,
                height=text_height,
                help=text_help
            )
            
            # Split mode selector (only show in fixed mode)
            if mode == "fixed":
                split_mode_options = {
                    "paragraph": tr("split.mode_paragraph"),
                    "line": tr("split.mode_line"),
                    "sentence": tr("split.mode_sentence"),
                }
                split_mode = st.selectbox(
                    tr("split.mode_label"),
                    options=list(split_mode_options.keys()),
                    format_func=lambda x: split_mode_options[x],
                    index=0,  # Default to paragraph mode
                    help=tr("split.mode_help")
                )
            else:
                split_mode = "paragraph"  # Default for generate mode (not used)
            
            # Title input (optional for both modes)
            title = st.text_input(
                tr("input.title"),
                placeholder=tr("input.title_placeholder"),
                help=tr("input.title_help")
            )
            
            # Number of scenes (only show in generate mode)
            if mode == "generate":
                n_scenes = st.slider(
                    tr("video.frames"),
                    min_value=3,
                    max_value=30,
                    value=5,
                    help=tr("video.frames_help"),
                    label_visibility="collapsed"
                )
                st.caption(tr("video.frames_label", n=n_scenes))
            else:
                # Fixed mode: n_scenes is ignored, set default value
                n_scenes = 5
                st.info(tr("video.frames_fixed_mode_hint"))
            
            return {
                "batch_mode": False,
                "mode": mode,
                "text": text,
                "title": title,
                "n_scenes": n_scenes,
                "split_mode": split_mode
            }
        
        else:
            # ================================================================
            # Batch mode (simplified YAGNI version)
            # ================================================================
            st.markdown(f"**{tr('batch.section_title')}**")
            
            # Batch rules info
            st.info(f"""
**{tr('batch.rules_title')}**
- ✅ {tr('batch.rule_1')}
- ✅ {tr('batch.rule_2')}
- ✅ {tr('batch.rule_3')}
            """)
            
            # Batch topics input
            text_input = st.text_area(
                tr("batch.topics_label"),
                height=300,
                placeholder=tr("batch.topics_placeholder"),
                help=tr("batch.topics_help")
            )
            
            # Split topics by newline
            if text_input:
                # Simple split by newline, filter empty lines
                topics = [
                    line.strip() 
                    for line in text_input.strip().split('\n') 
                    if line.strip()
                ]
                
                if topics:
                    # Check count limit
                    if len(topics) > 100:
                        st.error(tr("batch.count_error", count=len(topics)))
                        topics = []
                    else:
                        st.success(tr("batch.count_success", count=len(topics)))
                        
                        # Preview topics list
                        with st.expander(tr("batch.preview_title"), expanded=False):
                            for i, topic in enumerate(topics, 1):
                                st.markdown(f"`{i}.` {topic}")
                else:
                    topics = []
            else:
                topics = []
            
            st.markdown("---")
            
            # Title prefix (optional)
            title_prefix = st.text_input(
                tr("batch.title_prefix_label"),
                placeholder=tr("batch.title_prefix_placeholder"),
                help=tr("batch.title_prefix_help")
            )
            
            # Number of scenes (unified for all videos)
            n_scenes = st.slider(
                tr("batch.n_scenes_label"),
                min_value=3,
                max_value=30,
                value=5,
                help=tr("batch.n_scenes_help")
            )
            st.caption(tr("batch.n_scenes_caption", n=n_scenes))
            
            # Config info
            st.info(f"📌 {tr('batch.config_info')}")
            
            return {
                "batch_mode": True,
                "topics": topics,
                "mode": "generate",  # Fixed to AI generate content
                "title_prefix": title_prefix,
                "n_scenes": n_scenes,
            }


def render_bgm_section(key_prefix=""):
    """Render BGM selection section"""
    with st.container(border=True):
        st.markdown(f"**{tr('section.bgm')}**")
        
        with st.expander(tr("help.feature_description"), expanded=False):
            st.markdown(f"**{tr('help.what')}**")
            st.markdown(tr("bgm.what"))
            st.markdown(f"**{tr('help.how')}**")
            st.markdown(tr("bgm.how"))
        
        # Dynamically scan bgm folder for music files (merged from bgm/ and data/bgm/)
        from ai_video_tool.utils.os_util import list_resource_files
        
        try:
            all_files = list_resource_files("bgm")
            # Filter to audio files only
            audio_extensions = ('.mp3', '.wav', '.flac', '.m4a', '.aac', '.ogg')
            bgm_files = sorted([f for f in all_files if f.lower().endswith(audio_extensions)])
        except Exception as e:
            st.warning(f"Failed to load BGM files: {e}")
            bgm_files = []
        
        # Add special "None" option
        bgm_options = [tr("bgm.none")] + bgm_files
        
        # Default to "default.mp3" if exists, otherwise first option
        default_index = 0
        if "default.mp3" in bgm_files:
            default_index = bgm_options.index("default.mp3")
        
        bgm_choice = st.selectbox(
            "BGM",
            bgm_options,
            index=default_index,
            label_visibility="collapsed",
            key=f"{key_prefix}bgm_selector"
        )
        
        # BGM volume slider (only show when BGM is selected)
        if bgm_choice != tr("bgm.none"):
            bgm_volume = st.slider(
                tr("bgm.volume"),
                min_value=0.0,
                max_value=0.5,
                value=0.2,
                step=0.01,
                format="%.2f",
                key=f"{key_prefix}bgm_volume_slider",
                help=tr("bgm.volume_help")
            )

            # BGM fade controls (in / out) — Tier 2 upgrade.
            fade_col_in, fade_col_out = st.columns(2)
            with fade_col_in:
                bgm_fade_in = st.slider(
                    tr("bgm.fade_in"),
                    min_value=0.0,
                    max_value=10.0,
                    value=1.5,
                    step=0.5,
                    format="%.1fs",
                    key=f"{key_prefix}bgm_fade_in_slider",
                    help=tr("bgm.fade_in_help"),
                )
            with fade_col_out:
                bgm_fade_out = st.slider(
                    tr("bgm.fade_out"),
                    min_value=0.0,
                    max_value=10.0,
                    value=2.0,
                    step=0.5,
                    format="%.1fs",
                    key=f"{key_prefix}bgm_fade_out_slider",
                    help=tr("bgm.fade_out_help"),
                )
        else:
            bgm_volume = 0.2  # Default value when no BGM selected
            bgm_fade_in = 0.0
            bgm_fade_out = 0.0

        # BGM preview button (only if BGM is not "None")
        if bgm_choice != tr("bgm.none"):
            if st.button(tr("bgm.preview"), key=f"{key_prefix}preview_bgm", use_container_width=True):
                from ai_video_tool.utils.os_util import get_resource_path, resource_exists
                try:
                    if resource_exists("bgm", bgm_choice):
                        bgm_file_path = get_resource_path("bgm", bgm_choice)
                        st.audio(bgm_file_path)
                    else:
                        st.error(tr("bgm.preview_failed", file=bgm_choice))
                except Exception as e:
                    st.error(f"{tr('bgm.preview_failed', file=bgm_choice)}: {e}")

        # Use full filename for bgm_path (including extension)
        bgm_path = None if bgm_choice == tr("bgm.none") else bgm_choice

    return {
        "bgm_path": bgm_path,
        "bgm_volume": bgm_volume,
        "bgm_fade_in": bgm_fade_in,
        "bgm_fade_out": bgm_fade_out,
    }


def render_branding_section(key_prefix: str = ""):
    """Render branding controls: logo overlay + intro/outro clips.

    Returns:
        Dict with the user-selected values; safe to spread directly
        into the pipeline `**kwargs`.
    """
    import os
    from pathlib import Path

    branding: dict = {
        "logo_enabled": False,
        "logo_path": None,
        "logo_position": "bottom-right",
        "logo_size_pct": 12.0,
        "logo_opacity": 0.8,
        "logo_padding_pct": 3.0,
        "intro_video": None,
        "outro_video": None,
    }

    with st.container(border=True):
        st.markdown(f"**{tr('section.branding')}**")

        with st.expander(tr("branding.help_title"), expanded=False):
            st.markdown(tr("branding.help_body"))

        # ----- Logo overlay ------------------------------------------------
        logo_enabled = st.checkbox(
            tr("branding.logo_enabled"),
            value=False,
            help=tr("branding.logo_enabled_help"),
            key=f"{key_prefix}logo_enabled",
        )
        branding["logo_enabled"] = logo_enabled

        if logo_enabled:
            uploaded = st.file_uploader(
                tr("branding.logo_upload"),
                type=["png", "jpg", "jpeg", "webp"],
                key=f"{key_prefix}logo_uploader",
                help=tr("branding.logo_upload_help"),
            )
            if uploaded is not None:
                # Persist the uploaded file to a stable cache directory so
                # the FFmpeg post-process step can find it on disk.
                cache_dir = Path.home() / ".ai_video_tool" / "logo_cache"
                cache_dir.mkdir(parents=True, exist_ok=True)
                safe_name = uploaded.name.replace("/", "_").replace("\\", "_")
                cache_path = cache_dir / safe_name
                cache_path.write_bytes(uploaded.getbuffer())
                branding["logo_path"] = str(cache_path)

            if branding["logo_path"] and os.path.exists(branding["logo_path"]):
                st.image(branding["logo_path"], width=120, caption=tr("branding.logo_preview"))

            position_options = [
                "bottom-right", "bottom-left", "top-right", "top-left", "center",
            ]
            branding["logo_position"] = st.selectbox(
                tr("branding.logo_position"),
                options=position_options,
                index=0,
                format_func=lambda v: tr(f"branding.position.{v}"),
                key=f"{key_prefix}logo_position",
                help=tr("branding.logo_position_help"),
            )

            size_col, opacity_col, padding_col = st.columns(3)
            with size_col:
                branding["logo_size_pct"] = st.slider(
                    tr("branding.logo_size"),
                    min_value=4.0, max_value=40.0,
                    value=12.0, step=1.0, format="%.0f%%",
                    key=f"{key_prefix}logo_size_pct",
                    help=tr("branding.logo_size_help"),
                )
            with opacity_col:
                branding["logo_opacity"] = st.slider(
                    tr("branding.logo_opacity"),
                    min_value=0.1, max_value=1.0,
                    value=0.85, step=0.05, format="%.2f",
                    key=f"{key_prefix}logo_opacity",
                    help=tr("branding.logo_opacity_help"),
                )
            with padding_col:
                branding["logo_padding_pct"] = st.slider(
                    tr("branding.logo_padding"),
                    min_value=0.0, max_value=15.0,
                    value=3.0, step=0.5, format="%.1f%%",
                    key=f"{key_prefix}logo_padding_pct",
                    help=tr("branding.logo_padding_help"),
                )

        # ----- Intro / outro clips -----------------------------------------
        st.markdown("---")
        intro_outro_enabled = st.checkbox(
            tr("branding.intro_outro_enabled"),
            value=False,
            help=tr("branding.intro_outro_help"),
            key=f"{key_prefix}intro_outro_enabled",
        )
        if intro_outro_enabled:
            intro_col, outro_col = st.columns(2)
            with intro_col:
                intro_upload = st.file_uploader(
                    tr("branding.intro_upload"),
                    type=["mp4", "mov", "webm", "mkv"],
                    key=f"{key_prefix}intro_upload",
                    help=tr("branding.intro_help"),
                )
                if intro_upload is not None:
                    cache_dir = Path.home() / ".ai_video_tool" / "intro_cache"
                    cache_dir.mkdir(parents=True, exist_ok=True)
                    safe_name = intro_upload.name.replace("/", "_").replace("\\", "_")
                    cache_path = cache_dir / safe_name
                    cache_path.write_bytes(intro_upload.getbuffer())
                    branding["intro_video"] = str(cache_path)
            with outro_col:
                outro_upload = st.file_uploader(
                    tr("branding.outro_upload"),
                    type=["mp4", "mov", "webm", "mkv"],
                    key=f"{key_prefix}outro_upload",
                    help=tr("branding.outro_help"),
                )
                if outro_upload is not None:
                    cache_dir = Path.home() / ".ai_video_tool" / "outro_cache"
                    cache_dir.mkdir(parents=True, exist_ok=True)
                    safe_name = outro_upload.name.replace("/", "_").replace("\\", "_")
                    cache_path = cache_dir / safe_name
                    cache_path.write_bytes(outro_upload.getbuffer())
                    branding["outro_video"] = str(cache_path)

    return branding


def render_subtitle_section(key_prefix: str = ""):
    """Render subtitle styling controls (Phase B).

    Returns a dict ready to merge into pipeline ``**kwargs``.

    Default = OFF; when disabled the FFmpeg post-process simply skips
    the subtitle burn step and the video looks identical to before.
    """
    params: dict = {
        "subtitles_enabled": False,
        "subtitle_font_name": "Arial",
        "subtitle_font_size": 48,
        "subtitle_primary_color": "#FFFFFF",
        "subtitle_outline_color": "#000000",
        "subtitle_back_color": "#000000",
        "subtitle_outline": 2.0,
        "subtitle_shadow": 1.0,
        "subtitle_bold": True,
        "subtitle_alignment": 2,
        "subtitle_margin_v": 70,
    }

    with st.container(border=True):
        st.markdown(f"**{tr('section.subtitles')}**")
        with st.expander(tr("subtitles.help_title"), expanded=False):
            st.markdown(tr("subtitles.help_body"))

        enabled = st.checkbox(
            tr("subtitles.enabled"),
            value=False,
            help=tr("subtitles.enabled_help"),
            key=f"{key_prefix}subtitles_enabled",
        )
        params["subtitles_enabled"] = enabled

        if not enabled:
            return params

        font_options = [
            "Arial", "Roboto", "Inter", "Montserrat",
            "Noto Sans", "Noto Sans CJK", "DejaVu Sans",
        ]
        params["subtitle_font_name"] = st.selectbox(
            tr("subtitles.font"),
            options=font_options,
            index=0,
            key=f"{key_prefix}subtitle_font_name",
            help=tr("subtitles.font_help"),
        )

        size_col, primary_col, outline_col = st.columns(3)
        with size_col:
            params["subtitle_font_size"] = st.slider(
                tr("subtitles.font_size"),
                min_value=24, max_value=96,
                value=48, step=2,
                key=f"{key_prefix}subtitle_font_size",
                help=tr("subtitles.font_size_help"),
            )
        with primary_col:
            params["subtitle_primary_color"] = st.color_picker(
                tr("subtitles.primary_color"),
                value="#FFFFFF",
                key=f"{key_prefix}subtitle_primary_color",
                help=tr("subtitles.primary_color_help"),
            )
        with outline_col:
            params["subtitle_outline_color"] = st.color_picker(
                tr("subtitles.outline_color"),
                value="#000000",
                key=f"{key_prefix}subtitle_outline_color",
                help=tr("subtitles.outline_color_help"),
            )

        stroke_col, shadow_col, bold_col = st.columns(3)
        with stroke_col:
            params["subtitle_outline"] = st.slider(
                tr("subtitles.outline"),
                min_value=0.0, max_value=6.0,
                value=2.0, step=0.5, format="%.1fpx",
                key=f"{key_prefix}subtitle_outline",
                help=tr("subtitles.outline_help"),
            )
        with shadow_col:
            params["subtitle_shadow"] = st.slider(
                tr("subtitles.shadow"),
                min_value=0.0, max_value=6.0,
                value=1.0, step=0.5, format="%.1fpx",
                key=f"{key_prefix}subtitle_shadow",
                help=tr("subtitles.shadow_help"),
            )
        with bold_col:
            params["subtitle_bold"] = st.checkbox(
                tr("subtitles.bold"),
                value=True,
                key=f"{key_prefix}subtitle_bold",
                help=tr("subtitles.bold_help"),
            )

        position_options = ["bottom", "middle", "top"]
        position_label = st.radio(
            tr("subtitles.position"),
            options=position_options,
            index=0,
            horizontal=True,
            format_func=lambda v: tr(f"subtitles.position.{v}"),
            key=f"{key_prefix}subtitle_position",
            help=tr("subtitles.position_help"),
        )
        # Map UI position to ASS numpad alignment (centered horizontally).
        # 2 = bottom-center, 5 = middle-center, 8 = top-center.
        alignment_map = {"bottom": 2, "middle": 5, "top": 8}
        params["subtitle_alignment"] = alignment_map[position_label]

        params["subtitle_margin_v"] = st.slider(
            tr("subtitles.margin_v"),
            min_value=20, max_value=200,
            value=70, step=10, format="%dpx",
            key=f"{key_prefix}subtitle_margin_v",
            help=tr("subtitles.margin_v_help"),
        )

    return params


def render_multi_aspect_section(key_prefix: str = ""):
    """Render auto multi-aspect export controls (Phase B).

    Default = OFF. When ON, the pipeline emits the canonical render plus
    additional ``*_9x16.mp4`` / ``*_16x9.mp4`` / ``*_1x1.mp4`` siblings
    suitable for Shorts / YouTube / Instagram in a single render pass.
    """
    params: dict = {
        "multi_aspect_enabled": False,
        "multi_aspect_targets": [],
        "multi_aspect_background": "blur",
    }

    with st.container(border=True):
        st.markdown(f"**{tr('section.multi_aspect')}**")
        with st.expander(tr("multi_aspect.help_title"), expanded=False):
            st.markdown(tr("multi_aspect.help_body"))

        enabled = st.checkbox(
            tr("multi_aspect.enabled"),
            value=False,
            help=tr("multi_aspect.enabled_help"),
            key=f"{key_prefix}multi_aspect_enabled",
        )
        params["multi_aspect_enabled"] = enabled

        if not enabled:
            return params

        target_options = ["9:16", "16:9", "1:1"]
        selected = st.multiselect(
            tr("multi_aspect.targets"),
            options=target_options,
            default=target_options,
            key=f"{key_prefix}multi_aspect_targets",
            help=tr("multi_aspect.targets_help"),
        )
        params["multi_aspect_targets"] = selected

        bg_options = ["blur", "black"]
        params["multi_aspect_background"] = st.radio(
            tr("multi_aspect.background"),
            options=bg_options,
            index=0,
            horizontal=True,
            format_func=lambda v: tr(f"multi_aspect.background.{v}"),
            key=f"{key_prefix}multi_aspect_background",
            help=tr("multi_aspect.background_help"),
        )

    return params


def render_karaoke_section(key_prefix: str = ""):
    """Render Whisper word-level karaoke controls (Phase C).

    When enabled, the pipeline transcribes each scene's audio with Whisper
    (``faster-whisper`` if available, falling back to ``openai-whisper``)
    and burns an ASS overlay where the currently-spoken word is highlighted.

    The toggle is independent of plain subtitles — if karaoke is on the
    plain SRT path is bypassed.
    """
    params: dict = {
        "karaoke_enabled": False,
        "karaoke_model_size": "base",
        "karaoke_language": "",
        "karaoke_highlight_color": "#FFE74C",
    }

    with st.container(border=True):
        st.markdown(f"**{tr('section.karaoke')}**")
        with st.expander(tr("karaoke.help_title"), expanded=False):
            st.markdown(tr("karaoke.help_body"))

        enabled = st.checkbox(
            tr("karaoke.enabled"),
            value=False,
            help=tr("karaoke.enabled_help"),
            key=f"{key_prefix}karaoke_enabled",
        )
        params["karaoke_enabled"] = enabled

        if not enabled:
            return params

        col1, col2 = st.columns(2)
        with col1:
            params["karaoke_model_size"] = st.selectbox(
                tr("karaoke.model_size"),
                options=["tiny", "base", "small", "medium", "large"],
                index=1,
                key=f"{key_prefix}karaoke_model_size",
                help=tr("karaoke.model_size_help"),
            )
        with col2:
            language_choice = st.selectbox(
                tr("karaoke.language"),
                options=[
                    "auto",
                    "vi",
                    "en",
                    "zh",
                    "ja",
                    "ko",
                    "th",
                    "id",
                    "hi",
                    "ar",
                ],
                index=0,
                key=f"{key_prefix}karaoke_language",
                help=tr("karaoke.language_help"),
            )
            params["karaoke_language"] = (
                "" if language_choice == "auto" else language_choice
            )

        params["karaoke_highlight_color"] = st.color_picker(
            tr("karaoke.highlight_color"),
            value="#FFE74C",
            key=f"{key_prefix}karaoke_highlight_color",
            help=tr("karaoke.highlight_color_help"),
        )

    return params


def render_elevenlabs_section(key_prefix: str = ""):
    """Render ElevenLabs voice clone controls (Phase C).

    When enabled, the TTS service picks ``inference_mode='elevenlabs'`` and
    streams synthesis from ElevenLabs (cloned/standard voices). API key is
    read from the configured value or from the ``ELEVENLABS_API_KEY`` env
    var as fallback.
    """
    import os as _os

    params: dict = {
        "elevenlabs_enabled": False,
        "elevenlabs_api_key": "",
        "elevenlabs_voice_id": "",
        "elevenlabs_model_id": "eleven_multilingual_v2",
    }

    with st.container(border=True):
        st.markdown(f"**{tr('section.elevenlabs')}**")
        with st.expander(tr("elevenlabs.help_title"), expanded=False):
            st.markdown(tr("elevenlabs.help_body"))

        enabled = st.checkbox(
            tr("elevenlabs.enabled"),
            value=False,
            help=tr("elevenlabs.enabled_help"),
            key=f"{key_prefix}elevenlabs_enabled",
        )
        params["elevenlabs_enabled"] = enabled

        if not enabled:
            return params

        env_key = _os.environ.get("ELEVENLABS_API_KEY", "")
        params["elevenlabs_api_key"] = st.text_input(
            tr("elevenlabs.api_key"),
            value="",
            type="password",
            placeholder=("•" * 8 if env_key else "sk-..."),
            help=tr("elevenlabs.api_key_help"),
            key=f"{key_prefix}elevenlabs_api_key",
        )

        params["elevenlabs_voice_id"] = st.text_input(
            tr("elevenlabs.voice_id"),
            value="21m00Tcm4TlvDq8ikWAM",
            help=tr("elevenlabs.voice_id_help"),
            key=f"{key_prefix}elevenlabs_voice_id",
        )

        params["elevenlabs_model_id"] = st.selectbox(
            tr("elevenlabs.model_id"),
            options=[
                "eleven_multilingual_v2",
                "eleven_monolingual_v1",
                "eleven_turbo_v2_5",
            ],
            index=0,
            help=tr("elevenlabs.model_id_help"),
            key=f"{key_prefix}elevenlabs_model_id",
        )

    return params


def render_version_info():
    """Render version info and GitHub link"""
    with st.container(border=True):
        st.markdown(f"**{tr('version.title')}**")
        version = get_project_version()
        github_url = "https://github.com/whitelotusvnmedia-stack/ai-video-tool"
        
        # Version and GitHub link in one line
        github_url = "https://github.com/whitelotusvnmedia-stack/ai-video-tool"
        badge_url = "https://img.shields.io/github/stars/whitelotusvnmedia-stack/ai-video-tool"

        st.markdown(
            f'{tr("version.current")}: `{version}` &nbsp;&nbsp; '
            f'<a href="{github_url}" target="_blank">'
            f'<img src="{badge_url}" alt="GitHub stars" style="vertical-align: middle;">'
            f'</a>',
            unsafe_allow_html=True)

