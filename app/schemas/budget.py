from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator

ExpenseCategory = Literal["transport", "accommodation", "food", "activities", "shopping", "miscellaneous"]


class ExpenseInput(BaseModel):
    category: ExpenseCategory
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    description: str = Field(min_length=1, max_length=1000)
    expense_date: date

    @field_validator("description")
    @classmethod
    def description_must_have_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Description cannot be blank")
        return cleaned


class ExpenseResponse(BaseModel):
    id: str
    trip_id: str
    category: ExpenseCategory
    amount: float
    description: str
    expense_date: date
    currency: str


class BudgetSummary(BaseModel):
    trip_id: str
    currency: str
    budget: float
    spent: float
    remaining: float
    percent_used: float
    category_totals: dict[str, float]
    expenses: list[ExpenseResponse]
