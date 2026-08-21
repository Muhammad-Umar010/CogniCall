"""Unit tests for billing payment provider factory."""

import pytest

from app.modules.billing.providers.factory import get_payment_provider


def test_get_paddle_provider():
    provider = get_payment_provider("paddle")
    assert provider.provider_name == "paddle"


def test_get_lemon_squeezy_provider():
    provider = get_payment_provider("lemon_squeezy")
    assert provider.provider_name == "lemon_squeezy"


def test_get_stripe_provider():
    provider = get_payment_provider("stripe")
    assert provider.provider_name == "stripe"


def test_unknown_provider_raises():
    with pytest.raises(Exception):
        get_payment_provider("unknown_provider")
