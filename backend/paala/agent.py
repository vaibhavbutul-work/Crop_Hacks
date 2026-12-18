"""AI helpers through Strands Agents (AWS open source), on Amazon Bedrock or a local model.

Model provider, chosen by environment variables:
  BEDROCK_MODEL_ID=...                       Amazon Bedrock (the deployed stack, see infra/template.yaml)
  OLLAMA_MODEL=qwen2.5:1.5b [OLLAMA_HOST=]   a local open model through Ollama: no AWS account needed
                                             (docs/LOCAL_AWS.md)
Neither set: the functions return None and callers fall back to safe defaults. The farmer-facing advice
itself always comes from reviewed templates; the model only sorts unknown crops into a sensitivity class.
"""
from __future__ import annotations

import os
from functools import lru_cache

SENSITIVITY_CLASSES = ("very_sensitive", "moderate", "tolerant")


def provider() -> str | None:
    if os.environ.get("BEDROCK_MODEL_ID"):
        return "bedrock"
    if os.environ.get("OLLAMA_MODEL"):
        return "ollama"
    return None


def _enabled() -> bool:
    return provider() is not None


def _model():
    if provider() == "bedrock":
        from strands.models import BedrockModel  # type: ignore[import-not-found]

        return BedrockModel(model_id=os.environ["BEDROCK_MODEL_ID"], region_name=os.environ.get("AWS_REGION", "ap-south-1"))
    from strands.models.ollama import OllamaModel  # type: ignore[import-not-found]

    return OllamaModel(host=os.environ.get("OLLAMA_HOST", "http://localhost:11434"), model_id=os.environ["OLLAMA_MODEL"],
                       temperature=0)


@lru_cache(maxsize=1)
def _agent():
    from strands import Agent  # type: ignore[import-not-found]

    return Agent(
        model=_model(),
        system_prompt=(
            "You are an agronomy assistant for Indian farmers. Answer briefly and only with what is asked. "
            "Never invent pesticide or chemical doses."
        ),
        callback_handler=None,
    )


@lru_cache(maxsize=256)
def classify_crop_sensitivity(crop_name: str) -> str | None:
    """Sort an unknown crop into a frost-sensitivity class. Returns None if no model is configured or it fails."""
    if not _enabled():
        return None
    from .events import touch

    touch("strands", provider())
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
