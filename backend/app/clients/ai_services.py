"""HTTP client for CogniCall AI services."""

import httpx

from app.core.config.settings import settings


class AIServicesClient:
    """Calls ai-services for embeddings and related AI operations."""

    def __init__(self, base_url: str | None = None, api_key: str | None = None) -> None:
        self._base_url = (base_url or settings.AI_SERVICES_URL).rstrip("/")
        self._api_key = api_key if api_key is not None else settings.INTERNAL_API_KEY

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["X-Internal-Token"] = self._api_key
        return headers

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{self._base_url}/api/v1/embed",
                json={"texts": texts},
                headers=self._headers(),
            )
            if response.status_code == 503:
                detail = response.json()
                raise AIServicesConfigurationError(detail.get("message", "AI services not configured"))
            response.raise_for_status()
            payload = response.json()
            return payload["embeddings"]

    async def embed_query(self, text: str) -> list[float]:
        vectors = await self.embed_texts([text])
        return vectors[0]

    async def analyze_call_intelligence(self, **payload) -> dict:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{self._base_url}/api/v1/intelligence/analyze",
                json=payload,
                headers=self._headers(),
            )
            if response.status_code == 503:
                detail = response.json()
                raise AIServicesConfigurationError(
                    detail.get("message", "AI services not configured")
                )
            response.raise_for_status()
            return response.json()

    async def transcribe_audio(
        self,
        audio_bytes: bytes,
        *,
        language: str = "en",
        content_type: str = "audio/mpeg",
    ) -> dict:
        headers: dict[str, str] = {}
        if self._api_key:
            headers["X-Internal-Token"] = self._api_key
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{self._base_url}/api/v1/transcribe",
                files={"file": ("recording.mp3", audio_bytes, content_type)},
                data={"language": language},
                headers=headers,
            )
            if response.status_code == 503:
                detail = response.json()
                raise AIServicesConfigurationError(
                    detail.get("message", "STT provider not configured")
                )
            response.raise_for_status()
            return response.json()

    async def execute_agent(self, **payload) -> dict:
        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(
                    f"{self._base_url}/api/v1/agent/execute",
                    json=payload,
                    headers=self._headers(),
                )
        except httpx.HTTPError as exc:
            raise AIServicesConfigurationError(f"AI services unavailable: {exc}") from exc
        if response.status_code == 503:
            detail = response.json() if response.headers.get("content-type", "").startswith("application/json") else {}
            raise AIServicesConfigurationError(
                detail.get("message") or detail.get("detail") or "AI services not configured"
            )
        response.raise_for_status()
        return response.json()

    async def evaluate_practice(self, **payload) -> dict:
        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(
                    f"{self._base_url}/api/v1/practice/evaluate",
                    json=payload,
                    headers=self._headers(),
                )
        except httpx.HTTPError as exc:
            raise AIServicesConfigurationError(f"AI services unavailable: {exc}") from exc
        if response.status_code == 503:
            detail = response.json() if response.headers.get("content-type", "").startswith("application/json") else {}
            raise AIServicesConfigurationError(
                detail.get("message") or detail.get("detail") or "Evaluation provider not configured"
            )
        response.raise_for_status()
        return response.json()


class AIServicesConfigurationError(Exception):
    """AI services provider credentials or configuration missing."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message
