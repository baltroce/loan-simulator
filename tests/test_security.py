"""Origin-secret middleware and CORS tests."""

import pytest
from fastapi import status

SECRET = "test-secret-value"
LOAN = {"principal": "1000", "annual_rate_pct": "0", "years": 1}


@pytest.fixture
def secured(monkeypatch):
    """Enable the origin secret for one test."""
    monkeypatch.setenv("ORIGIN_SECRET", SECRET)


@pytest.mark.usefixtures("secured")
def test_missing_secret_header_is_rejected(client):
    """Without the header the API returns 403."""
    response = client.post("/api/calc/loan", json=LOAN)
    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert SECRET not in response.text


@pytest.mark.usefixtures("secured")
def test_wrong_secret_header_is_rejected(client):
    """A wrong secret returns 403."""
    response = client.post("/api/calc/loan", json=LOAN, headers={"X-Origin-Secret": "nope"})
    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.usefixtures("secured")
def test_correct_secret_header_is_accepted(client):
    """The right secret reaches the route."""
    response = client.post("/api/calc/loan", json=LOAN, headers={"X-Origin-Secret": SECRET})
    assert response.status_code == status.HTTP_200_OK


@pytest.mark.usefixtures("secured")
def test_unknown_route_is_also_protected(client):
    """The check covers every route, even ones that do not exist (403, not 404)."""
    assert client.get("/anything").status_code == status.HTTP_403_FORBIDDEN
    assert client.get("/api/scenarios").status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.usefixtures("secured")
def test_health_is_open_without_secret(client):
    """/health skips the secret check."""
    assert client.get("/health").status_code == status.HTTP_200_OK


@pytest.mark.usefixtures("secured")
def test_preflight_passes_without_secret(client):
    """CORS is outermost, so a preflight succeeds without the header."""
    response = client.options(
        "/api/calc/loan",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST"},
    )
    assert response.status_code == status.HTTP_200_OK
    assert response.headers["access-control-allow-origin"] == "*"


def test_empty_secret_allows_requests(client):
    """With no ORIGIN_SECRET configured every request is allowed."""
    assert client.post("/api/calc/loan", json=LOAN).status_code == status.HTTP_200_OK
