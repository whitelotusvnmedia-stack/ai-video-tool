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
Session state management for web UI
"""

import streamlit as st
from loguru import logger

from web.i18n import get_language, set_language
from web.utils.async_helpers import run_async


def init_session_state():
    """Initialize session state variables"""
    if "language" not in st.session_state:
        # Use auto-detected system language
        st.session_state.language = get_language()


def init_i18n():
    """Initialize internationalization"""
    # Locales are already loaded and system language detected on import
    # Get language from session state or use auto-detected system language
    if "language" not in st.session_state:
        st.session_state.language = get_language()  # Use auto-detected language
    
    # Set current language
    set_language(st.session_state.language)


def get_ai_video_tool():
    """
    Get initialized AI Video Tool instance with proper caching and cleanup
    
    Uses st.session_state to cache the instance per user session.
    ComfyKit is lazily initialized and automatically recreated on config changes.
    """
    from ai_video_tool.service import AIVideoToolCore
    from ai_video_tool.config import config_manager
    
    # Compute config hash for change detection
    import hashlib
    import json
    config_dict = config_manager.config.to_dict()
    # Only track ComfyUI config for hash (other config changes don't need core recreation)
    comfyui_config = config_dict.get("comfyui", {})
    config_hash = hashlib.md5(json.dumps(comfyui_config, sort_keys=True).encode()).hexdigest()
    
    # Check if we need to create or recreate core instance
    need_recreate = False
    if 'ai_video_tool' not in st.session_state:
        need_recreate = True
        logger.info("Creating new AIVideoToolCore instance (first time)")
    elif st.session_state.get('ai_video_tool_config_hash') != config_hash:
        need_recreate = True
        logger.info("Configuration changed, recreating AIVideoToolCore instance")
        # Cleanup old instance
        old_core = st.session_state.ai_video_tool
        try:
            run_async(old_core.cleanup())
        except Exception as e:
            logger.warning(f"Failed to cleanup old AIVideoToolCore: {e}")
    
    if need_recreate:
        # Create and initialize new instance
        ai_video_tool = AIVideoToolCore()
        run_async(ai_video_tool.initialize())
        
        # Cache in session state
        st.session_state.ai_video_tool = ai_video_tool
        st.session_state.ai_video_tool_config_hash = config_hash
        logger.info("✅ AIVideoToolCore initialized and cached")
    else:
        ai_video_tool = st.session_state.ai_video_tool
        logger.debug("Reusing cached AIVideoToolCore instance")
    
    return ai_video_tool

