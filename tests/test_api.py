"""REST API tests: calc endpoints, bounds, scenario CRUD, health."""

from decimal import Decimal

import pytest
from fastapi import status

LOAN = {"principal": "200000", "annual_rate_pct": "4", "years": 30, "extra_monthly": "0"}
SAVINGS = {
    "initial": "1000",
    "monthly_contribution": "100",
    "annual_rate_pct": "5",
    "years": 10,
    "inflation_pct": "2",
}

# (path, base payload, {field: (min, max)}); years are integers, the rest Decimals.
BOUNDS = {
    "/api/calc/loan": (
        LOAN,
        {"principal": (0, 10_000_000), "annual_rate_pct": (0, 30), "years": (1, 40), "extra_monthly": (0, 100_000)},
    ),
    "/api/calc/savings": (
        SAVINGS,
        {
            "initial": (0, 10_000_000),
            "monthly_contribution": (0, 100_000),
            "annual_rate_pct": (0, 30),
            "years": (1, 40),
            "inflation_pct": (0, 20),
        },
    ),
}


def _bound_cases():
    for path, (base, fields) in BOUNDS.items():
        for field, (low, high) in fields.items():
            step = 1 if field == "years" else Decimal("0.01")
            for value, ok in ((low, True), (high, True), (low - step, False), (high + step, False)):
                yield pytest.param(path, base, field, value, ok, id=f"{path}-{field}-{value}")


def test_health_returns_ok(client):
    """GET /health answers 200 with status ok."""
    response = client.get("/health")
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"status": "ok"}


def test_calc_loan_returns_spec_payment_as_string(client):
    """200000 at 4% for 30 years pays 954.83, serialized as a string."""
    body = client.post("/api/calc/loan", json=LOAN).json()
    assert body["payment"] == "954.83"
    assert body["payoff_months"] == 360
    assert len(body["yearly"]) == 30
    assert body["yearly"][-1]["balance"] == "0.00"


def test_calc_loan_extra_payment_saves_interest(client):
    """Extra payments shorten the loan and report interest_saved."""
    body = client.post("/api/calc/loan", json={**LOAN, "extra_monthly": "200"}).json()
    assert body["payoff_months"] < 360
    assert Decimal(body["interest_saved"]) > 0


def test_calc_savings_zero_rate_adds_contributions_only(client):
    """A 0% account ends with initial plus contributions and no interest."""
    payload = {"initial": "1000", "monthly_contribution": "100", "annual_rate_pct": "0", "years": 1}
    body = client.post("/api/calc/savings", json=payload).json()
    assert body["final_balance"] == "2200.00"
    assert body["interest_earned"] == "0.00"
    assert body["real_final_balance"] == "2200.00"


def test_calc_savings_inflation_lowers_real_balance(client):
    """10% inflation over 2 years turns 1000 into 826.45 in today's money."""
    payload = {
        "initial": "1000",
        "monthly_contribution": "0",
        "annual_rate_pct": "0",
        "years": 2,
        "inflation_pct": "10",
    }
    assert client.post("/api/calc/savings", json=payload).json()["real_final_balance"] == "826.45"


@pytest.mark.parametrize(("path", "base", "field", "value", "ok"), list(_bound_cases()))
def test_calc_bounds_accept_edge_and_reject_outside(client, path, base, field, value, ok):
    """Each bound succeeds exactly on the edge and returns 422 just outside."""
    payload = {**base, field: value if field == "years" else str(value)}
    assert client.post(path, json=payload).status_code == (status.HTTP_200_OK if ok else status.HTTP_422_UNPROCESSABLE_CONTENT)


def test_calc_rejects_unknown_field(client):
    """Unexpected fields return 422."""
    assert client.post("/api/calc/loan", json={**LOAN, "bogus": 1}).status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


def test_calc_rejects_fractional_cents(client):
    """More than two decimals for money returns 422."""
    assert client.post("/api/calc/loan", json={**LOAN, "principal": "100.001"}).status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


def test_scenario_create_recomputes_and_stores_results(client):
    """POST /api/scenarios stores server-computed results."""
    response = client.post("/api/scenarios", json={"type": "loan", "name": "House", "inputs": LOAN})
    assert response.status_code == status.HTTP_201_CREATED
    body = response.json()
    assert body["type"] == "loan"
    assert body["name"] == "House"
    assert body["results"]["payment"] == "954.83"
    assert body["inputs"]["principal"] == "200000"


def test_scenario_create_rejects_client_supplied_results(client):
    """Clients cannot inject results: the extra field returns 422."""
    payload = {"type": "loan", "name": "x", "inputs": LOAN, "results": {"payment": "1.00"}}
    assert client.post("/api/scenarios", json=payload).status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


def test_scenario_create_rejects_mismatched_inputs(client):
    """Savings inputs under type loan return 422."""
    payload = {"type": "loan", "name": "x", "inputs": SAVINGS}
    assert client.post("/api/scenarios", json=payload).status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


def test_scenario_create_rejects_unknown_type(client):
    """An unknown scenario type returns 422."""
    payload = {"type": "mortgage", "name": "x", "inputs": LOAN}
    assert client.post("/api/scenarios", json=payload).status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


def test_scenario_create_rejects_out_of_range_inputs(client):
    """Bounds also apply to saved scenarios."""
    payload = {"type": "loan", "name": "x", "inputs": {**LOAN, "years": 41}}
    assert client.post("/api/scenarios", json=payload).status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


def test_scenario_list_get_and_delete(client):
    """Create, list (newest first), get, delete, then 404."""
    first = client.post("/api/scenarios", json={"type": "loan", "name": "A", "inputs": LOAN}).json()
    second = client.post("/api/scenarios", json={"type": "savings", "name": "B", "inputs": SAVINGS}).json()

    listing = client.get("/api/scenarios").json()
    assert [item["id"] for item in listing] == [second["id"], first["id"]]
    assert client.get(f"/api/scenarios/{first['id']}").json()["name"] == "A"
    assert client.get(f"/api/scenarios/{second['id']}").json()["results"]["final_balance"]

    assert client.delete(f"/api/scenarios/{first['id']}").status_code == status.HTTP_204_NO_CONTENT
    assert client.get(f"/api/scenarios/{first['id']}").status_code == status.HTTP_404_NOT_FOUND
    assert len(client.get("/api/scenarios").json()) == 1


def test_scenario_unknown_id_returns_404(client):
    """GET and DELETE of an unknown id return 404."""
    assert client.get("/api/scenarios/999").status_code == status.HTTP_404_NOT_FOUND
    assert client.delete("/api/scenarios/999").status_code == status.HTTP_404_NOT_FOUND
