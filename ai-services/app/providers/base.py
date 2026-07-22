"""Base AI provider protocol."""

from abc import ABC, abstractmethod
from typing import Any


class AIProvider(ABC):
    @property
    @abstractmethod
    def provider_name(self) -> str:
        ...
