"""Canonical CogniCall subscription plans.

Prices are stored and compared as integer cents only. Display strings are
derived with integer division — never floating-point money math.
"""

from __future__ import annotations

from dataclasses import dataclass


def format_usd_cents(cents: int) -> str:
    """Format integer cents as a USD amount string (e.g. 109999 -> '1,099.99')."""
    sign = "-" if cents < 0 else ""
    dollars, remainder = divmod(abs(cents), 100)
    dollar_part = f"{dollars:,}"
    return f"{sign}{dollar_part}.{remainder:02d}"


def add_calendar_months(year: int, month: int, day: int, months: int) -> tuple[int, int, int]:
    """Add calendar months without floating-point math. Clamps to month end."""
    import calendar

    month_index = month - 1 + months
    year += month_index // 12
    month = month_index % 12 + 1
    last_day = calendar.monthrange(year, month)[1]
    return year, month, min(day, last_day)


@dataclass(frozen=True)
class Plan:
    id: str
    name: str
    price_cents: int
    currency: str
    interval: str
    interval_count: int
    interval_label: str
    features: tuple[str, ...]
    is_trial: bool = False
    is_public: bool = True
    usage_unlimited: bool = True

    def __post_init__(self) -> None:
        if not isinstance(self.price_cents, int):
            raise TypeError("price_cents must be an int")
        if self.price_cents < 0:
            raise ValueError("price_cents cannot be negative")

    @property
    def display_price(self) -> str:
        return format_usd_cents(self.price_cents)

    @property
    def billing_interval_months(self) -> int:
        if self.interval == "year":
            return 12 * self.interval_count
        return self.interval_count

    def as_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "price_cents": self.price_cents,
            "display_price": self.display_price,
            "currency": self.currency,
            "interval": self.interval,
            "interval_count": self.interval_count,
            "interval_label": self.interval_label,
            "features": list(self.features),
            "is_trial": self.is_trial,
            "usage_unlimited": self.usage_unlimited,
        }


UNLIMITED_USAGE_FEATURE = "Unlimited voice usage"

TRIAL_PLAN = Plan(
    id="free_trial",
    name="Free Trial",
    price_cents=0,
    currency="USD",
    interval="month",
    interval_count=1,
    interval_label="1 Month",
    features=(UNLIMITED_USAGE_FEATURE, "Full platform access during trial"),
    is_trial=True,
    is_public=False,
)

STANDARD_PLAN = Plan(
    id="standard",
    name="Standard",
    price_cents=9999,
    currency="USD",
    interval="month",
    interval_count=1,
    interval_label="1 Month",
    features=(UNLIMITED_USAGE_FEATURE, "AI voice agents", "Call intelligence & analytics"),
)

PRO_PLAN = Plan(
    id="pro",
    name="Pro",
    price_cents=19999,
    currency="USD",
    interval="month",
    interval_count=3,
    interval_label="3 Months",
    features=(UNLIMITED_USAGE_FEATURE, "AI voice agents", "Call intelligence & analytics"),
)

PRO_PLUS_PLAN = Plan(
    id="pro_plus",
    name="Pro Plus",
    price_cents=49999,
    currency="USD",
    interval="month",
    interval_count=6,
    interval_label="6 Months",
    features=(UNLIMITED_USAGE_FEATURE, "AI voice agents", "Call intelligence & analytics"),
)

ULTIMATE_PLAN = Plan(
    id="ultimate",
    name="Ultimate",
    price_cents=109999,
    currency="USD",
    interval="year",
    interval_count=1,
    interval_label="1 Year",
    features=(UNLIMITED_USAGE_FEATURE, "AI voice agents", "Call intelligence & analytics"),
)

ALL_PLANS: tuple[Plan, ...] = (
    TRIAL_PLAN,
    STANDARD_PLAN,
    PRO_PLAN,
    PRO_PLUS_PLAN,
    ULTIMATE_PLAN,
)

PUBLIC_PLANS: tuple[Plan, ...] = tuple(plan for plan in ALL_PLANS if plan.is_public)

PLANS_BY_ID: dict[str, Plan] = {plan.id: plan for plan in ALL_PLANS}

# Backward-compatible catalog shape used by older list_plans callers.
PLAN_CATALOG: list[dict] = [plan.as_dict() for plan in PUBLIC_PLANS]


def get_plan(plan_id: str) -> Plan | None:
    return PLANS_BY_ID.get(plan_id)


def get_public_plan(plan_id: str) -> Plan | None:
    plan = get_plan(plan_id)
    if plan is None or not plan.is_public:
        return None
    return plan
