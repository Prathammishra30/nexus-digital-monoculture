"""Intent only. No register, credentials or tools in model input."""

import os
import re
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

Kind = Literal[
    "self_resilience",
    "failure_pairs",
    "systemic",
    "outage",
    "mitigate",
    "common",
    "regulatory",
    "concentration",
    "unknown",
]


class Intent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Kind
    target: str | None = Field(None, max_length=160)
    hours: int | None = Field(None, gt=0, le=8760)


class Planner(Protocol):
    def plan(self, question: str) -> dict: ...


class Offline:
    def plan(self, question):
        q = question.lower()
        hours = re.search(r"\b(\d+)\s*hours?", q)
        for kind, pattern in [
            ("regulatory", "rbi|regulat|clause"),
            ("mitigate", "backup|mitigat|protect"),
            ("common", "common.mode|shared upstream"),
            ("concentration", "concentration|hhi"),
            ("systemic", "largest|systemic|single point|spof"),
            ("outage", "outage|fail|down|unavailable|what if|switch off"),
        ]:
            if re.search(pattern, q):
                return {"kind": kind, "hours": int(hours[1]) if hours else None}
        return {"kind": "unknown"}


class Gemini:
    def __init__(self, model):
        self.model = model
        self.tokens = None

    def plan(self, question):
        from google import genai
        from google.genai import types

        options = types.HttpOptions(
            timeout=2500, retry_options=types.HttpRetryOptions(attempts=1)
        )
        with genai.Client(
            api_key=os.environ["GEMINI_API_KEY"], http_options=options
        ) as client:
            answer = client.models.generate_content(
                model=self.model,
                contents=question,
                config=types.GenerateContentConfig(
                    system_instruction="Classify the request. Extract only verbatim target names. No tool calls.",
                    max_output_tokens=min(
                        512, max(64, int(os.getenv("NEXUS_MODEL_TOKENS", "256")))
                    ),
                    response_mime_type="application/json",
                    response_schema=Intent,
                ),
            )
            self.actual_model = getattr(answer, "model_version", None)
            if answer.usage_metadata:
                self.tokens = answer.usage_metadata.total_token_count
            return Intent.model_validate_json(answer.text).model_dump()


def configured(mode):
    model = os.getenv("NEXUS_GEMINI_MODEL")
    if (
        mode == "LOCAL_DEMO"
        and model
        and os.getenv("GEMINI_API_KEY")
        and os.getenv("NEXUS_PLANNER") == "gemini"
    ):
        return Gemini(model)
    return Offline()
