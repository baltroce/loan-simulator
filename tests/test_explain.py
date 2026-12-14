"""Explainer tests with a fake Bedrock client: cache, daily cap, errors, payload."""

import json
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from fastapi import status
from sqlalchemy import func, select

from app import explain, services
from app.db import SessionLocal
from app.main import app
from app.models import Explanation
from app.schemas import LoanInput, LoanScenarioCreate
from tests.fakes import FakeBedrockClient

SAVINGS = {
    "initial": "1000",
    "monthly_contribution": "100",
    "annual_rate_pct": "5",
    "years": 10,
    "inflation_pct": "2",
}
SECRET_NAME = "my private house name"


@pytest.fixture
def fake():
    """Replace the real Bedrock client with a fake for one test."""
    fake_client = FakeBedrockClient()
    app.dependency_overrides[explain.get_bedrock_client] = lambda: fake_client
    yield fake_client
    app.dependency_overrides.clear()


def _loan_inputs(principal: str = "200000") -> dict:
    return {"principal": principal, "annual_rate_pct": "4", "years": 30, "extra_monthly": "0"}


def _create(client, kind: str = "loan", principal: str = "200000", name: str = "Scenario") -> int:
    inputs = _loan_inputs(principal) if kind == "loan" else SAVINGS
    response = client.post("/api/scenarios", json={"type": kind, "name": name, "inputs": inputs})
    return response.json()["id"]


def _explain(client, *scenario_ids: int):
    return client.post("/api/explain", json={"scenario_ids": list(scenario_ids)})


def _stored_explanations() -> int:
    with SessionLocal() as session:
        return session.scalar(select(func.count()).select_from(Explanation))


def test_explain_returns_text_with_disclaimer_and_calls_model_once(client, fake):
    """A fresh explanation ends with the disclaimer, is not cached, and uses the configured model."""
    response = _explain(client, _create(client))
    body = response.json()
    assert response.status_code == status.HTTP_200_OK
    assert body["cached"] is False
    assert body["model"] == "amazon.nova-lite-v1:0"
    assert body["text"] == "Fake explanation.\n\nEducational only, not financial advice."
    assert len(fake.calls) == 1
    assert fake.calls[0]["inferenceConfig"] == {"temperature": 0.2, "maxTokens": 400}


def test_explain_sends_only_compact_inputs_and_results(client, fake):
    """The model gets inputs and key results, never the yearly schedule or the scenario name."""
    _explain(client, _create(client, name=SECRET_NAME))
    sent = fake.calls[0]["messages"][0]["content"][0]["text"]
    payload = json.loads(sent)
    assert "yearly" not in sent
    assert SECRET_NAME not in sent
    assert payload[0]["results"]["payment"] == "954.83"
    assert payload[0]["inputs"]["principal"] == "200000"


def test_explain_second_identical_request_is_cached_without_model_call(client, fake):
    """The same request again returns cached=true and makes no second call."""
    scenario_id = _create(client)
    first = _explain(client, scenario_id).json()
    second = _explain(client, scenario_id).json()
    assert second["cached"] is True
    assert second["text"] == first["text"]
    assert len(fake.calls) == 1
    assert _stored_explanations() == 1


def test_explain_model_change_bypasses_cache(client, fake, monkeypatch):
    """A different BEDROCK_MODEL_ID is a different cache key."""
    scenario_id = _create(client)
    _explain(client, scenario_id)
    monkeypatch.setenv("BEDROCK_MODEL_ID", "other.model-v1:0")
    body = _explain(client, scenario_id).json()
    assert body["cached"] is False
    assert body["model"] == "other.model-v1:0"
    assert len(fake.calls) == 2


def test_explain_31st_fresh_call_returns_429_and_cache_hits_do_not_count(client, fake):
    """Cache hits are free; the 31st fresh call in a day is rejected; cached answers still work."""
    ids = [_create(client, principal=str(100_000 + step * 1000)) for step in range(31)]
    for _ in range(3):
        assert _explain(client, ids[0]).status_code == status.HTTP_200_OK
    for scenario_id in ids[1:30]:
        assert _explain(client, scenario_id).status_code == status.HTTP_200_OK
    assert len(fake.calls) == 30

    assert _explain(client, ids[30]).status_code == status.HTTP_429_TOO_MANY_REQUESTS
    assert len(fake.calls) == 30
    assert _explain(client, ids[0]).json()["cached"] is True


def _seed_explanations(count: int, created_at: datetime) -> None:
    with SessionLocal() as session:
        session.add_all(
            Explanation(cache_key=f"seed-{created_at.isoformat()}-{index}", text="x", model="m", created_at=created_at)
            for index in range(count)
        )
        session.commit()


def _new_loan_scenario_id() -> int:
    payload = LoanScenarioCreate(type="loan", name="n", inputs=LoanInput(principal=Decimal(1000), annual_rate_pct=0, years=1))
    with SessionLocal() as session:
        return services.create_scenario(session, payload).id


def test_explain_cap_counts_only_rows_since_midnight_utc():
    """30 rows from yesterday do not block today; 30 rows from today do."""
    scenario_id = _new_loan_scenario_id()
    _seed_explanations(explain.DAILY_CAP, datetime(2026, 1, 1, 23, 59, tzinfo=UTC))
    now = datetime(2026, 1, 2, 0, 0, 1, tzinfo=UTC)
    with SessionLocal() as session:
        result = explain.explain_scenarios(session, FakeBedrockClient(), [scenario_id], "m", now=now)
    assert result.cached is False

    _seed_explanations(explain.DAILY_CAP, datetime(2026, 1, 2, 0, 0, 0, tzinfo=UTC))
    with SessionLocal() as session, pytest.raises(explain.DailyCapReached):
        explain.explain_scenarios(session, FakeBedrockClient(), [scenario_id], "other", now=now)


def test_explain_compares_two_scenarios_of_same_type(client, fake):
    """Two loans produce one call carrying both scenarios."""
    response = _explain(client, _create(client), _create(client, principal="300000"))
    assert response.status_code == status.HTTP_200_OK
    assert len(json.loads(fake.calls[0]["messages"][0]["content"][0]["text"])) == 2


def test_explain_mixed_types_returns_422_without_model_call(client, fake):
    """A loan and a savings scenario cannot be compared."""
    response = _explain(client, _create(client, "loan"), _create(client, "savings"))
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    assert fake.calls == []


def test_explain_unknown_id_returns_404(client, fake):
    """An unknown id returns 404, also when the other id exists."""
    assert _explain(client, 999).status_code == status.HTTP_404_NOT_FOUND
    assert _explain(client, _create(client), 999).status_code == status.HTTP_404_NOT_FOUND
    assert fake.calls == []


@pytest.mark.parametrize("scenario_ids", [[], [1, 2, 3], [1, 1]])
def test_explain_rejects_bad_id_lists(client, fake, scenario_ids):
    """Empty, more than two, or duplicate ids return 422."""
    response = client.post("/api/explain", json={"scenario_ids": scenario_ids})
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


def test_explain_bedrock_error_returns_502_and_stores_nothing(client, fake):
    """A Bedrock failure returns a generic 502, caches nothing, and a retry calls the model again."""
    scenario_id = _create(client)
    fake.fail = True
    response = _explain(client, scenario_id)
    assert response.status_code == status.HTTP_502_BAD_GATEWAY
    assert "outage" not in response.text
    assert _stored_explanations() == 0

    fake.fail = False
    assert _explain(client, scenario_id).json()["cached"] is False


def test_explain_malformed_bedrock_response_returns_502(client, fake):
    """An unusable model response is treated as a Bedrock error."""
    fake.malformed = True
    assert _explain(client, _create(client)).status_code == status.HTTP_502_BAD_GATEWAY
    assert _stored_explanations() == 0
