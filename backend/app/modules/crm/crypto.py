"""Application-level Fernet encryption for CRM credentials."""

from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from app.core.exceptions.handlers import CogniCallException
from app.modules.crm.config import encryption_secret, is_encryption_configured


class EncryptionNotConfiguredError(CogniCallException):
    def __init__(self) -> None:
        super().__init__(
            "CRM credential encryption is not configured",
            code="CONFIGURATION_REQUIRED",
        )


def _fernet() -> Fernet:
    if not is_encryption_configured():
        raise EncryptionNotConfiguredError()
    digest = hashlib.sha256(encryption_secret().encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(plaintext: str) -> str:
    if not plaintext:
        raise ValueError("Cannot encrypt empty credential")
    return _fernet().encrypt(plaintext.encode("utf-8")).decode("ascii")


def decrypt_secret(token: str) -> str:
    if not token:
        raise ValueError("Cannot decrypt empty credential")
    try:
        return _fernet().decrypt(token.encode("ascii")).decode("utf-8")
    except InvalidToken as exc:
        raise CogniCallException(
            "Stored CRM credentials could not be decrypted",
            code="CONFIGURATION_REQUIRED",
        ) from exc
