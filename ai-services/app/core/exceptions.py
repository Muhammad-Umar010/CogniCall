"""AI Services domain exceptions."""


class AIServiceError(Exception):
    """Base exception for AI service errors."""

    def __init__(self, message: str, code: str = "AI_ERROR") -> None:
        self.message = message
        self.code = code
        super().__init__(message)


class ProviderNotConfiguredError(AIServiceError):
    """Provider credentials or configuration missing."""

    def __init__(self, provider: str, detail: str) -> None:
        super().__init__(
            f"Provider '{provider}' is not configured: {detail}",
            code="PROVIDER_NOT_CONFIGURED",
        )
        self.provider = provider


class ProviderError(AIServiceError):
    """External provider call failed."""

    def __init__(self, provider: str, detail: str) -> None:
        super().__init__(f"Provider '{provider}' error: {detail}", code="PROVIDER_ERROR")
        self.provider = provider


class ValidationError(AIServiceError):
    """Request validation failed."""

    def __init__(self, detail: str) -> None:
        super().__init__(detail, code="VALIDATION_ERROR")


class ConversationNotFoundError(AIServiceError):
    """Conversation session not found."""

    def __init__(self, conversation_id: str) -> None:
        super().__init__(f"Conversation '{conversation_id}' not found", code="NOT_FOUND")
        self.conversation_id = conversation_id


class UnauthorizedError(AIServiceError):
    """Internal service authentication failed."""

    def __init__(self, detail: str = "Unauthorized") -> None:
        super().__init__(detail, code="UNAUTHORIZED")
