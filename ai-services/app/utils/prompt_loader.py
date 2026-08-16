"""Prompt template loader."""

from pathlib import Path

from app.core.config import settings

PROMPTS_DIR = settings.prompts_path


class PromptLoader:
    """Loads and renders prompt templates from the prompts/ directory."""

    def __init__(self, prompts_dir: Path | None = None) -> None:
        self._dir = prompts_dir or settings.prompts_path

    def load_system_prompt(self, template_name: str = "base_agent") -> str:
        path = self._dir / "system" / f"{template_name}.md"
        if not path.exists():
            raise FileNotFoundError(f"System prompt not found: {path}")
        return path.read_text(encoding="utf-8")

    def load_agent_prompt(self, direction: str, template_name: str) -> str:
        path = self._dir / "agents" / direction / f"{template_name}.md"
        if not path.exists():
            raise FileNotFoundError(f"Agent prompt not found: {path}")
        return path.read_text(encoding="utf-8")

    def render_prompt(self, template: str, variables: dict[str, str]) -> str:
        result = template
        for key, value in variables.items():
            result = result.replace(f"{{{{ {key} }}}}", value)
        return result
