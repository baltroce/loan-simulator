"""MCP server: four hand-written, read-only tools that call the same service functions as REST."""

from typing import Any

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError

from app import explain, services
from app.api import EXPLAIN_ERRORS
from app.db import SessionLocal
from app.schemas import (
    Amount,
    ExplainRequest,
    InflationPct,
    LoanInput,
    RatePct,
    SavingsInput,
    ScenarioOut,
    SmallAmount,
    Years,
)

mcp = FastMCP("Loan & Savings Simulator")


def _dump(result, include_yearly: bool) -> dict[str, Any]:
    """JSON-safe dict (money as strings), without the yearly schedule unless asked."""
    return result.model_dump(mode="json", exclude=None if include_yearly else {"yearly"})


@mcp.tool
def calculate_loan(
    principal: Amount,
    annual_rate_pct: RatePct,
    years: Years,
    extra_monthly: SmallAmount = 0,
    include_yearly: bool = False,
) -> dict[str, Any]:
    """Calculate a loan: payment, total interest, payoff months and interest saved by extra payments."""
    inputs = LoanInput(
        principal=principal, annual_rate_pct=annual_rate_pct, years=years, extra_monthly=extra_monthly
    )
    return _dump(services.calculate_loan(inputs), include_yearly)


@mcp.tool
def calculate_savings(
    initial: Amount,
    monthly_contribution: SmallAmount,
    annual_rate_pct: RatePct,
    years: Years,
    inflation_pct: InflationPct = 0,
    include_yearly: bool = False,
) -> dict[str, Any]:
    """Calculate savings growth: final balance, interest earned and the balance in today's money."""
    inputs = SavingsInput(
        initial=initial,
        monthly_contribution=monthly_contribution,
        annual_rate_pct=annual_rate_pct,
        years=years,
        inflation_pct=inflation_pct,
    )
    return _dump(services.calculate_savings(inputs), include_yearly)


@mcp.tool
def list_scenarios() -> list[dict[str, Any]]:
    """List saved scenarios (newest first) with inputs and key results, without yearly schedules."""
    with SessionLocal() as session:
        scenarios = [ScenarioOut.model_validate(scenario) for scenario in services.list_scenarios(session)]
    summaries = [scenario.model_dump(mode="json") for scenario in scenarios]
    for summary in summaries:
        summary["results"].pop("yearly", None)
    return summaries


@mcp.tool
def explain_scenarios(scenario_ids: list[int]) -> dict[str, Any]:
    """Explain one saved scenario, or compare two of the same type, in plain language."""
    request = ExplainRequest(scenario_ids=scenario_ids)
    try:
        with SessionLocal() as session:
            result = explain.explain_scenarios(
                session, explain.get_bedrock_client(), request.scenario_ids, explain.get_model_id()
            )
    except explain.ExplainError as error:
        raise ToolError(EXPLAIN_ERRORS[type(error)][1]) from error
    return result.model_dump(mode="json")
