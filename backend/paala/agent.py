"""AI helpers on Amazon Bedrock, used through Strands Agents.

Everything here is optional at runtime: if Bedrock is not configured (local development,
or the AWS account is not active yet) the functions return None and callers fall back to
safe defaults. The farmer-facing advice itself always comes from reviewed templates.
"""
from __future__ import annotations

import os
from functools import lru_cache

SENSITIVITY_CLASSES = ("very_sensitive", "moderate", "tolerant")


def _enabled() -> bool:
    return bool(os.environ.get("BEDROCK_MODEL_ID"))


@lru_cache(maxsize=1)
def _agent():
    from strands import Agent  # type: ignore[import-not-found]
    from strands.models import BedrockModel  # type: ignore[import-not-found]

    model = BedrockModel(model_id=os.environ["BEDROCK_MODEL_ID"], region_name=os.environ.get("AWS_REGION", "ap-south-1"))
    return Agent(
        model=model,
        system_prompt=(
            "You are an agronomy assistant for Indian farmers. Answer briefly and only with what is asked. "
            "Never invent pesticide or chemical doses."
        ),
        callback_handler=None,
    )


@lru_cache(maxsize=256)
def classify_crop_sensitivity(crop_name: str) -> str | None:
    """Sort an unknown crop into a frost-sensitivity class. Returns None if Bedrock is unavailable."""
    if not _enabled():
        return None
    try:
        prompt = (
            f"Crop: {crop_name!r} (may be a local Indian name). How sensitive is it to frost during the Indian winter? "
            f"Reply with exactly one word from: {', '.join(SENSITIVITY_CLASSES)}."
        )
        answer = str(_agent()(prompt)).strip().lower()
    except Exception:  # noqa: BLE001 - never let the AI path break an advisory
        return None
    for cls in SENSITIVITY_CLASSES:
        if cls in answer:
            return cls
    return None
