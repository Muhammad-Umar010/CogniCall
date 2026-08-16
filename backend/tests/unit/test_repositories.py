"""Test repository layer."""

import pytest

from app.repositories.base import BaseRepository
from app.models import Agent


def test_base_repository_requires_model():
    repo = BaseRepository(None, Agent)  # type: ignore[arg-type]
    assert repo._model is Agent
