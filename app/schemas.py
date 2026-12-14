"""Pydantic request/response models. Bounds follow SPEC.md; Decimals serialize as strings."""

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ScenarioType(StrEnum):
    """Kind of scenario a calculation or stored record belongs to."""

    LOAN = "loan"
    SAVINGS = "savings"


Amount = Annotated[Decimal, Field(ge=0, le=10_000_000, decimal_places=2)]
SmallAmount = Annotated[Decimal, Field(ge=0, le=100_000, decimal_places=2)]
RatePct = Annotated[Decimal, Field(ge=0, le=30, decimal_places=4)]
InflationPct = Annotated[Decimal, Field(ge=0, le=20, decimal_places=4)]
Years = Annotated[int, Field(ge=1, le=40)]


class _Strict(BaseModel):
    """Base for request models: unknown fields are rejected."""

    model_config = ConfigDict(extra="forbid")


class LoanInput(_Strict):
    """Loan calculation inputs."""

    principal: Amount
    annual_rate_pct: RatePct
    years: Years
    extra_monthly: SmallAmount = Decimal(0)


class SavingsInput(_Strict):
    """Savings calculation inputs."""

    initial: Amount
    monthly_contribution: SmallAmount
    annual_rate_pct: RatePct
    years: Years
    inflation_pct: InflationPct = Decimal(0)


class LoanYear(BaseModel):
    """One aggregated year of a loan schedule."""

    year: int
    interest: Decimal
    principal: Decimal
    balance: Decimal


class LoanResult(BaseModel):
    """Loan calculation result."""

    payment: Decimal
    total_interest: Decimal
    total_paid: Decimal
    payoff_months: int
    interest_saved: Decimal
    yearly: list[LoanYear]


class SavingsYear(BaseModel):
    """One year of a savings projection."""

    year: int
    balance: Decimal
    contributed: Decimal
    interest: Decimal
    real_balance: Decimal


class SavingsResult(BaseModel):
    """Savings calculation result."""

    final_balance: Decimal
    total_contributed: Decimal
    interest_earned: Decimal
    real_final_balance: Decimal
    yearly: list[SavingsYear]


class LoanScenarioCreate(_Strict):
    """Request to save a loan scenario; results are always recomputed server-side."""

    type: Literal[ScenarioType.LOAN]
    name: str = Field(min_length=1, max_length=100)
    inputs: LoanInput


class SavingsScenarioCreate(_Strict):
    """Request to save a savings scenario; results are always recomputed server-side."""

    type: Literal[ScenarioType.SAVINGS]
    name: str = Field(min_length=1, max_length=100)
    inputs: SavingsInput


NewScenario = LoanScenarioCreate | SavingsScenarioCreate
ScenarioCreate = Annotated[NewScenario, Field(discriminator="type")]


class ScenarioOut(BaseModel):
    """A stored scenario with its inputs and computed results."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    type: ScenarioType
    name: str
    inputs: dict[str, Any]
    results: dict[str, Any]
    created_at: datetime


class ExplainRequest(_Strict):
    """Explain one scenario, or compare two of the same type."""

    scenario_ids: Annotated[list[int], Field(min_length=1, max_length=2)]

    @model_validator(mode="after")
    def _ids_are_distinct(self) -> "ExplainRequest":
        if len(set(self.scenario_ids)) != len(self.scenario_ids):
            raise ValueError("scenario_ids must be distinct")
        return self


class ExplainOut(BaseModel):
    """Explanation text, whether it came from the cache, and the model used."""

    text: str
    cached: bool
    model: str
