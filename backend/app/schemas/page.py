from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    """Generic paginated response envelope used by all list endpoints."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    items: list[T]
    total: int = Field(..., description="Total matching rows (without limit/offset).")
    limit: int = Field(..., ge=1, le=500)
    offset: int = Field(..., ge=0)
