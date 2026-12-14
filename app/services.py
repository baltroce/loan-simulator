"""Calculation and scenario functions shared by REST (and MCP later)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.calc.loan import loan_schedule
from app.calc.savings import savings_projection
from app.models import Scenario
from app.schemas import (
    LoanInput,
    LoanResult,
    LoanScenarioCreate,
    SavingsInput,
    SavingsResult,
    SavingsScenarioCreate,
    ScenarioType,
)


def calculate_loan(inputs: LoanInput) -> LoanResult:
    """Compute a loan schedule summary."""
    return LoanResult(**loan_schedule(**inputs.model_dump()))


def calculate_savings(inputs: SavingsInput) -> SavingsResult:
    """Compute a savings projection."""
    return SavingsResult(**savings_projection(**inputs.model_dump()))


_CALCULATORS = {
    ScenarioType.LOAN: calculate_loan,
    ScenarioType.SAVINGS: calculate_savings,
}


def create_scenario(session: Session, payload: LoanScenarioCreate | SavingsScenarioCreate) -> Scenario:
    """Recompute results from the inputs and store the scenario."""
    results = _CALCULATORS[payload.type](payload.inputs)
    scenario = Scenario(
        type=payload.type.value,
        name=payload.name,
        inputs=payload.inputs.model_dump(mode="json"),
        results=results.model_dump(mode="json"),
    )
    session.add(scenario)
    session.commit()
    return scenario


def list_scenarios(session: Session) -> list[Scenario]:
    """Return all scenarios, newest first."""
    return list(session.scalars(select(Scenario).order_by(Scenario.id.desc())))


def get_scenario(session: Session, scenario_id: int) -> Scenario | None:
    """Return one scenario or None."""
    return session.get(Scenario, scenario_id)


def delete_scenario(session: Session, scenario_id: int) -> bool:
    """Delete a scenario; return False if it does not exist."""
    scenario = session.get(Scenario, scenario_id)
    if scenario is None:
        return False
    session.delete(scenario)
    session.commit()
    return True
