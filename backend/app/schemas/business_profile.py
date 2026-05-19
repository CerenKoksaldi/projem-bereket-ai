from pydantic import BaseModel, ConfigDict


class FixedExpenseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    monthly_amount_cents: int
    currency: str
    is_active: bool


class BusinessProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    sector: str
    category_focus: list[str]
    description: str | None
    founded_year: int | None
    language: str
    is_active: bool


class BusinessProfileExpenses(BaseModel):
    expenses: list[FixedExpenseRead]
    total_monthly_cents: int
