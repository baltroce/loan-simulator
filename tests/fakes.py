"""Fake Bedrock client for tests: no network, records every call."""

from typing import Any


class FakeBedrockClient:
    """Mimics bedrock-runtime's converse(); counts calls and can fail or return junk."""

    def __init__(self, reply: str = "Fake explanation.", fail: bool = False, malformed: bool = False):
        self.reply = reply
        self.fail = fail
        self.malformed = malformed
        self.calls: list[dict[str, Any]] = []

    def converse(self, **kwargs: Any) -> dict[str, Any]:
        """Record the call, then fail, return junk, or return the canned reply."""
        self.calls.append(kwargs)
        if self.fail:
            raise RuntimeError("simulated Bedrock outage")
        if self.malformed:
            return {"unexpected": True}
        return {"output": {"message": {"content": [{"text": self.reply}]}}}
