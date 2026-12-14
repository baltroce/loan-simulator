"""LLM explainer: compact payload, DB cache, daily cap, Bedrock Converse call.

The model only explains numbers Python already computed. It never sees the full
schedule, scenario names, or any other user-written text.
"""

import hashlib
import json
import logging
import os
from datetime import UTC, datetime
from functools import lru_cache
from typing import Any, Protocol

import boto3
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Explanation, Scenario
from app.schemas import ExplainOut

logger = logging.getLogger(__name__)

PROMPT_VERSION = "v1"
DAILY_CAP = 30
DISCLAIMER = "Educational only, not financial advice."
DEFAULT_MODEL_ID = "amazon.nova-lite-v1:0"
DEFAULT_REGION = "us-east-2"
TEMPERATURE = 0.2
MAX_TOKENS = 400
SYSTEM_PROMPT = (
    "You explain loan and savings calculation results to a non-expert. "
    "Use plain language and at most 150 words. "
    "Use only the numbers in the JSON you are given; never invent or recompute numbers. "
    "Give no advice or recommendations. If two scenarios are given, compare them."
)


class ExplainError(Exception):
    """Base class for explainer failures; the API maps each subclass to an HTTP status."""


class ScenarioNotFound(ExplainError):
    """A requested scenario id does not exist."""


class MixedScenarioTypes(ExplainError):
    """A comparison mixes loan and savings scenarios."""


class DailyCapReached(ExplainError):
    """The daily limit of fresh LLM calls has been used."""


class BedrockUnavailable(ExplainError):
    """The Bedrock call failed or returned an unusable response."""


class BedrockClient(Protocol):
    """The part of boto3's bedrock-runtime client that the explainer uses."""

    def converse(self, **kwargs: Any) -> dict[str, Any]:
        """Call the Bedrock Converse API."""


@lru_cache
def get_bedrock_client() -> BedrockClient:
    """Create the real Bedrock client once (credentials come from the EC2 role)."""
    return boto3.client("bedrock-runtime", region_name=os.environ.get("AWS_REGION", DEFAULT_REGION))


def get_model_id() -> str:
    """Model id from BEDROCK_MODEL_ID."""
    return os.environ.get("BEDROCK_MODEL_ID", DEFAULT_MODEL_ID)


def _compact(scenario: Scenario) -> dict[str, Any]:
    """Inputs and key results only: no yearly schedule and no scenario name."""
    results = {key: value for key, value in scenario.results.items() if key != "yearly"}
    return {"type": scenario.type, "inputs": scenario.inputs, "results": results}


def _cache_key(payload: list[dict[str, Any]], model_id: str) -> str:
    raw = json.dumps({"payload": payload, "prompt": PROMPT_VERSION, "model": model_id}, sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()


def _fresh_calls_today(session: Session, now: datetime) -> int:
    start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    query = select(func.count()).select_from(Explanation).where(Explanation.created_at >= start_of_day)
    return session.scalar(query)


def _ask_model(client: BedrockClient, model_id: str, payload: list[dict[str, Any]]) -> str:
    """Call Bedrock and return the plain text; any failure becomes BedrockUnavailable."""
    try:
        response = client.converse(
            modelId=model_id,
            system=[{"text": SYSTEM_PROMPT}],
            messages=[{"role": "user", "content": [{"text": json.dumps(payload, sort_keys=True)}]}],
            inferenceConfig={"temperature": TEMPERATURE, "maxTokens": MAX_TOKENS},
        )
        return response["output"]["message"]["content"][0]["text"].strip()
    except Exception as error:
        logger.error("Bedrock call failed: %s", type(error).__name__)
        raise BedrockUnavailable from error


def explain_scenarios(
    session: Session,
    client: BedrockClient,
    scenario_ids: list[int],
    model_id: str,
    now: datetime | None = None,
) -> ExplainOut:
    """Explain 1 scenario or compare 2 of the same type; cached by inputs, prompt version and model."""
    now = now or datetime.now(UTC)
    scenarios = [session.get(Scenario, scenario_id) for scenario_id in scenario_ids]
    if any(scenario is None for scenario in scenarios):
        raise ScenarioNotFound
    if len({scenario.type for scenario in scenarios}) > 1:
        raise MixedScenarioTypes

    payload = [_compact(scenario) for scenario in scenarios]
    key = _cache_key(payload, model_id)
    cached = session.scalar(select(Explanation).where(Explanation.cache_key == key))
    if cached:
        return ExplainOut(text=cached.text, cached=True, model=cached.model)

    if _fresh_calls_today(session, now) >= DAILY_CAP:
        raise DailyCapReached
    text = f"{_ask_model(client, model_id, payload)}\n\n{DISCLAIMER}"
    session.add(Explanation(cache_key=key, text=text, model=model_id, created_at=now))
    session.commit()
    return ExplainOut(text=text, cached=False, model=model_id)
