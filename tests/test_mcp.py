"""MCP tests: in-memory FastMCP client for the tools, HTTP client for the /mcp mount."""

import asyncio
from decimal import Decimal

import pytest
from fastapi import status
from fastmcp import Client
from fastmcp.exceptions import ToolError

from app import explain, services
from app.db import SessionLocal
from app.mcp_server import mcp
from app.schemas import LoanInput, LoanScenarioCreate
from tests.fakes import FakeBedrockClient

TOOL_NAMES = {"calculate_loan", "calculate_savings", "list_scenarios", "explain_scenarios"}
LOAN_ARGS = {"principal": "200000", "annual_rate_pct": "4", "years": 30}
SAVINGS_ARGS = {"initial": "1000", "monthly_contribution": "100", "annual_rate_pct": "0", "years": 1}
INITIALIZE = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}},
}
MCP_HEADERS = {"Accept": "application/json, text/event-stream"}


def _call(tool: str, arguments: dict | None = None):
    """Call a tool through the in-memory client and return its structured content."""

    async def run():
        async with Client(mcp) as mcp_client:
            result = await mcp_client.call_tool(tool, arguments or {})
            return result.structured_content

    content = asyncio.run(run())
    return content.get("result", content) if isinstance(content, dict) and set(content) == {"result"} else content


def _save_loan(principal: int = 1000) -> int:
    payload = LoanScenarioCreate(
        type="loan", name="n", inputs=LoanInput(principal=Decimal(principal), annual_rate_pct=0, years=1)
    )
    with SessionLocal() as session:
        return services.create_scenario(session, payload).id


def test_mcp_lists_exactly_the_four_read_only_tools():
    """The server exposes the four spec tools and no write or delete tool."""

    async def run():
        async with Client(mcp) as mcp_client:
            return {tool.name for tool in await mcp_client.list_tools()}

    names = asyncio.run(run())
    assert names == TOOL_NAMES
    assert not any(word in name for name in names for word in ("create", "save", "delete", "update"))


def test_calculate_loan_returns_spec_payment_without_yearly_by_default():
    """200000 at 4% for 30 years pays 954.83 and include_yearly defaults to False."""
    result = _call("calculate_loan", LOAN_ARGS)
    assert result["payment"] == "954.83"
    assert result["payoff_months"] == 360
    assert "yearly" not in result


def test_calculate_loan_include_yearly_returns_schedule():
    """include_yearly=True adds the yearly rows."""
    result = _call("calculate_loan", {**LOAN_ARGS, "include_yearly": True})
    assert len(result["yearly"]) == 30


def test_calculate_savings_zero_rate_without_yearly_by_default():
    """A 0% account ends with initial plus contributions; yearly is off by default."""
    result = _call("calculate_savings", SAVINGS_ARGS)
    assert result["final_balance"] == "2200.00"
    assert "yearly" not in result
    assert len(_call("calculate_savings", {**SAVINGS_ARGS, "include_yearly": True})["yearly"]) == 1


def test_calculate_loan_rejects_out_of_range_input():
    """Spec bounds apply to MCP too."""
    with pytest.raises(ToolError):
        _call("calculate_loan", {**LOAN_ARGS, "years": 41})


def test_list_scenarios_returns_saved_scenarios_without_yearly():
    """Saved scenarios are listed newest first, with key results only."""
    assert _call("list_scenarios") == []
    first, second = _save_loan(1000), _save_loan(2000)
    listing = _call("list_scenarios")
    assert [item["id"] for item in listing] == [second, first]
    assert listing[0]["results"]["payment"] == "166.67"
    assert "yearly" not in listing[0]["results"]


def test_explain_scenarios_returns_text_with_disclaimer_and_uses_cache(monkeypatch):
    """The tool explains through the shared explainer; a repeat is cached with no second call."""
    fake = FakeBedrockClient()
    monkeypatch.setattr(explain, "get_bedrock_client", lambda: fake)
    scenario_id = _save_loan()
    first = _call("explain_scenarios", {"scenario_ids": [scenario_id]})
    second = _call("explain_scenarios", {"scenario_ids": [scenario_id]})
    assert first["text"].endswith("Educational only, not financial advice.")
    assert (first["cached"], second["cached"]) == (False, True)
    assert len(fake.calls) == 1


def test_explain_scenarios_unknown_id_gives_generic_error(monkeypatch):
    """An unknown id raises a tool error with a generic message."""
    monkeypatch.setattr(explain, "get_bedrock_client", lambda: FakeBedrockClient())
    with pytest.raises(ToolError, match="Scenario not found"):
        _call("explain_scenarios", {"scenario_ids": [999]})


def test_explain_scenarios_bedrock_error_gives_generic_error(monkeypatch):
    """A Bedrock failure does not leak details through MCP."""
    monkeypatch.setattr(explain, "get_bedrock_client", lambda: FakeBedrockClient(fail=True))
    with pytest.raises(ToolError, match="Explanation service unavailable") as error:
        _call("explain_scenarios", {"scenario_ids": [_save_loan()]})
    assert "outage" not in str(error.value)


@pytest.mark.parametrize("path", ["/mcp", "/mcp/"])
def test_mcp_route_requires_origin_secret(client, monkeypatch, path):
    """/mcp returns 403 without the header when ORIGIN_SECRET is set."""
    monkeypatch.setenv("ORIGIN_SECRET", "test-secret-value")
    response = client.post(path, json=INITIALIZE, headers=MCP_HEADERS)
    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_mcp_route_works_over_http_with_secret(client, monkeypatch):
    """With the right header the mounted MCP app answers an initialize request."""
    monkeypatch.setenv("ORIGIN_SECRET", "test-secret-value")
    headers = {**MCP_HEADERS, "X-Origin-Secret": "test-secret-value"}
    response = client.post("/mcp/", json=INITIALIZE, headers=headers)
    assert response.status_code == status.HTTP_200_OK
