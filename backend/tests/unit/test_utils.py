"""Unit tests for core utilities."""

from app.utils.helpers import slugify, mask_phone_number, is_valid_uuid


def test_slugify():
    assert slugify("Hello World!") == "hello-world"
    assert slugify("  CogniCall Platform  ") == "cognicall-platform"


def test_mask_phone_number():
    assert mask_phone_number("+1234567890") == "+1*******7890"


def test_is_valid_uuid():
    assert is_valid_uuid("550e8400-e29b-41d4-a716-446655440000") is True
    assert is_valid_uuid("not-a-uuid") is False
