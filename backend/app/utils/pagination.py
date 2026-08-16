"""Pagination helpers."""

import math
from typing import TypeVar

from pydantic import BaseModel

T = TypeVar("T")


def build_paginated_response(
    items: list[T],
    total: int,
    page: int,
    page_size: int,
) -> dict[str, object]:
    pages = max(1, math.ceil(total / page_size)) if page_size else 1
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": pages,
    }


class PaginatedResult(BaseModel):
    items: list
    total: int
    page: int
    page_size: int
    pages: int
