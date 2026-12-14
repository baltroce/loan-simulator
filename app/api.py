"""REST routes. All logic lives in app.services."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import services
from app.db import get_session
from app.schemas import (
    LoanInput,
    LoanResult,
    SavingsInput,
    SavingsResult,
    ScenarioCreate,
    ScenarioOut,
)

router = APIRouter(prefix="/api")
SessionDep = Annotated[Session, Depends(get_session)]


def _not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found")


@router.post("/calc/loan")
def calc_loan(inputs: LoanInput) -> LoanResult:
    """Calculate a loan."""
    return services.calculate_loan(inputs)


@router.post("/calc/savings")
def calc_savings(inputs: SavingsInput) -> SavingsResult:
    """Calculate a savings projection."""
    return services.calculate_savings(inputs)


@router.post("/scenarios", status_code=status.HTTP_201_CREATED)
def create_scenario(payload: ScenarioCreate, session: SessionDep) -> ScenarioOut:
    """Save a scenario (results recomputed on the server)."""
    return services.create_scenario(session, payload)


@router.get("/scenarios")
def list_scenarios(session: SessionDep) -> list[ScenarioOut]:
    """List saved scenarios."""
    return services.list_scenarios(session)


@router.get("/scenarios/{scenario_id}")
def get_scenario(scenario_id: int, session: SessionDep) -> ScenarioOut:
    """Get one saved scenario."""
    scenario = services.get_scenario(session, scenario_id)
    if scenario is None:
        raise _not_found()
    return scenario


@router.delete("/scenarios/{scenario_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_scenario(scenario_id: int, session: SessionDep) -> None:
    """Delete a saved scenario."""
    if not services.delete_scenario(session, scenario_id):
        raise _not_found()
