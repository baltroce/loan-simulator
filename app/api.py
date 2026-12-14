"""REST routes. All logic lives in app.services."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import explain, services
from app.db import get_session
from app.schemas import (
    ExplainOut,
    ExplainRequest,
    LoanInput,
    LoanResult,
    SavingsInput,
    SavingsResult,
    ScenarioCreate,
    ScenarioOut,
)

router = APIRouter(prefix="/api")
SessionDep = Annotated[Session, Depends(get_session)]


BedrockDep = Annotated[explain.BedrockClient, Depends(explain.get_bedrock_client)]

# Generic messages only: details stay in the logs.
EXPLAIN_ERRORS = {
    explain.ScenarioNotFound: (status.HTTP_404_NOT_FOUND, "Scenario not found"),
    explain.MixedScenarioTypes: (status.HTTP_422_UNPROCESSABLE_CONTENT, "Scenarios must have the same type"),
    explain.DailyCapReached: (status.HTTP_429_TOO_MANY_REQUESTS, "Daily explanation limit reached"),
    explain.BedrockUnavailable: (status.HTTP_502_BAD_GATEWAY, "Explanation service unavailable"),
}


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


@router.post("/explain")
def explain_scenarios(request: ExplainRequest, session: SessionDep, client: BedrockDep) -> ExplainOut:
    """Explain one scenario, or compare two of the same type."""
    try:
        return explain.explain_scenarios(session, client, request.scenario_ids, explain.get_model_id())
    except explain.ExplainError as error:
        status_code, detail = EXPLAIN_ERRORS[type(error)]
        raise HTTPException(status_code=status_code, detail=detail) from error
