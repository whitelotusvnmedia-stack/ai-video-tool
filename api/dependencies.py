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
FastAPI Dependencies

Provides dependency injection for AIVideoToolCore and other services.
"""

from typing import Annotated
from fastapi import Depends
from loguru import logger

from ai_video_tool.service import AIVideoToolCore


# Global AI Video Tool instance
_ai_video_tool_instance: AIVideoToolCore = None


async def get_ai_video_tool() -> AIVideoToolCore:
    """
    Get AI Video Tool core instance (dependency injection)
    
    Returns:
        AIVideoToolCore instance
    """
    global _ai_video_tool_instance
    
    if _ai_video_tool_instance is None:
        _ai_video_tool_instance = AIVideoToolCore()
        await _ai_video_tool_instance.initialize()
        logger.info("✅ AI Video Tool initialized for API")
    
    return _ai_video_tool_instance


async def shutdown_ai_video_tool():
    """Shutdown AI Video Tool instance and cleanup resources"""
    global _ai_video_tool_instance
    if _ai_video_tool_instance:
        logger.info("Shutting down AI Video Tool...")
        await _ai_video_tool_instance.cleanup()
        _ai_video_tool_instance = None
    
    from ai_video_tool.services.frame_html import HTMLFrameGenerator
    await HTMLFrameGenerator.close_browser()


# Type alias for dependency injection
AIVideoToolDep = Annotated[AIVideoToolCore, Depends(get_ai_video_tool)]

