"""Unit tests for the Topic Agent (JSON detection + parsing)."""
from __future__ import annotations

import json

import pytest

from ai_video_tool.agents.topic_agent import TopicAgent


def test_detects_json_input():
    agent = TopicAgent(gemini=None)
    assert agent.looks_like_json('[{"scene":1,"text":"hi"}]') is True
    assert agent.looks_like_json("Đây là một chủ đề bình thường") is False


def test_parses_valid_json_script():
    agent = TopicAgent(gemini=None)
    payload = json.dumps([
        {"scene": 1, "text": "Câu một.", "visual_prompt": "globe", "duration": 4},
        {"scene": 2, "text": "Câu hai.", "visual_prompt": "city", "duration": 5},
    ], ensure_ascii=False)
    scenes = agent.expand(payload)
    assert len(scenes) == 2
    assert scenes[0].text == "Câu một."
    assert scenes[0].duration == 4.0
    assert scenes[1].image_query == "city"
    assert scenes[0].index == 1
    assert scenes[1].index == 2


def test_malformed_json_raises():
    agent = TopicAgent(gemini=None)
    with pytest.raises(ValueError):
        agent.expand("[ {bad json,, }, {oops} ]")


def test_plain_text_falls_back_to_script_split_when_no_gemini():
    agent = TopicAgent(gemini=None)
    text = "Câu một. Câu hai. Câu ba."
    scenes = agent.expand(text)
    assert len(scenes) >= 1
    assert all(s.text for s in scenes)


def test_extract_json_with_fences():
    agent = TopicAgent(gemini=None)
    raw = '```json\n[{"scene":1,"text":"hi"}]\n```'
    out = agent._extract_json(raw)
    assert out.startswith("[") and out.endswith("]")
    parsed = json.loads(out)
    assert parsed[0]["text"] == "hi"
