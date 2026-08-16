"""Test prompt loader."""

from pathlib import Path

import pytest

from app.utils.prompt_loader import PromptLoader, PROMPTS_DIR


def test_prompts_dir_exists():
    assert PROMPTS_DIR.exists()


def test_load_system_prompt():
    loader = PromptLoader()
    if (PROMPTS_DIR / "system" / "base_agent.md").exists():
        prompt = loader.load_system_prompt("base_agent")
        assert "voice agent" in prompt.lower()


def test_render_prompt():
    loader = PromptLoader()
    result = loader.render_prompt("Hello {{ name }}", {"name": "World"})
    assert result == "Hello World"
