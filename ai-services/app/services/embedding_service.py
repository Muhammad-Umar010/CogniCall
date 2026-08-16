"""Embedding generation service."""

from app.providers.factory import get_llm_provider


class EmbeddingService:
    def __init__(self) -> None:
        self._llm = get_llm_provider()

    async def embed_texts(self, texts: list[str]) -> tuple[list[list[float]], str]:
        vectors = await self._llm.embed_batch(texts)
        model = getattr(self._llm, "_embedding_model", "unknown")
        return vectors, str(model)
