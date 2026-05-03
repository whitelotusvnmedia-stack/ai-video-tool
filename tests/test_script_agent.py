"""Unit tests for the ScriptAgent."""
from __future__ import annotations

from ai_video_tool.agents.script_agent import ScriptAgent, ScriptOptions


def test_split_basic_vietnamese():
    text = (
        "Iran vừa gửi một tín hiệu hòa bình bất ngờ. "
        "Trọng tâm là eo biển Hormuz, nơi từng đối đầu. "
        "Giá dầu có thể giảm nhanh chóng."
    )
    agent = ScriptAgent(ScriptOptions(min_words_per_scene=3, max_words_per_scene=20))
    scenes = agent.split(text)
    assert len(scenes) == 3
    assert all(s.text for s in scenes)
    assert all(s.index == i + 1 for i, s in enumerate(scenes))


def test_split_handles_empty_input():
    agent = ScriptAgent()
    assert agent.split("") == []
    assert agent.split("   \n  \t  ") == []


def test_split_extracts_keywords():
    text = "The Eiffel Tower is in Paris. Paris is the capital of France."
    agent = ScriptAgent(ScriptOptions(keywords_per_scene=3))
    scenes = agent.split(text)
    assert len(scenes) >= 1
    # Stopwords like "the", "is", "of" should be filtered out.
    for s in scenes:
        for kw in s.keywords:
            assert kw not in {"the", "is", "of", "in"}


def test_long_unpunctuated_text_falls_back_to_commas():
    long_text = (
        "Một câu rất dài không có dấu chấm câu nào trong đó, "
        "nhưng có rất nhiều dấu phẩy phân tách các mệnh đề khác nhau, "
        "để chúng ta vẫn có thể chia thành các cảnh ngắn hơn"
    )
    agent = ScriptAgent(ScriptOptions(max_chars_per_scene=80))
    scenes = agent.split(long_text)
    assert len(scenes) >= 2


def test_merge_short_sentences():
    text = "Hi. Hello. Welcome to the show."
    agent = ScriptAgent(ScriptOptions(min_words_per_scene=4, max_words_per_scene=20))
    scenes = agent.split(text)
    # Short sentences should be merged together
    assert len(scenes) == 1


def test_keyword_query_is_set():
    text = "President Biden announced a new climate policy in Washington today."
    agent = ScriptAgent()
    scenes = agent.split(text)
    assert scenes
    assert scenes[0].image_query  # non-empty image search query
