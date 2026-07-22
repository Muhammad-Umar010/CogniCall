"""Supabase storage client wrapper."""

from app.core.config.settings import settings


class StorageClient:
    """Wrapper for Supabase object storage operations."""

    def __init__(self) -> None:
        self._bucket = settings.SUPABASE_STORAGE_BUCKET
        # TODO: Initialize Supabase client when credentials are configured

    async def upload_file(self, path: str, data: bytes, content_type: str) -> str:
        """Upload a file and return its public URL."""
        raise NotImplementedError("Supabase upload — not yet implemented")

    async def delete_file(self, path: str) -> bool:
        """Delete a file from storage."""
        raise NotImplementedError("Supabase delete — not yet implemented")

    async def get_signed_url(self, path: str, expires_in: int = 3600) -> str:
        """Generate a signed URL for private file access."""
        raise NotImplementedError("Supabase signed URL — not yet implemented")
