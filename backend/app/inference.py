"""Inference layer: talks to the model. Nothing else in the app does."""
import asyncio
import json
import os
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import yaml

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENAI_URL = "https://api.openai.com/v1/responses"
CONFIG_PATH = Path(__file__).resolve().parents[1] / "config" / "models.yaml"


class ModelError(Exception):
    """Only safe, public error messages; never include upstream response bodies."""


def chat_config() -> dict:
    return yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))["chat"]


def model_info() -> dict:
    config = chat_config()
    return {"provider": config["provider"], "model": config["model"]}


def _key(config: dict) -> str:
    variable = {"openai": "OPENAI_API_KEY", "openrouter": "OPENROUTER_API_KEY"}.get(config["provider"])
    if not variable:
        raise ModelError("The chat provider configuration is invalid.")
    return os.getenv(variable, "").strip()


def llm_mode() -> str:
    """"live" when a key is set, "sample" for the canned reply."""
    return "live" if _key(chat_config()) else "sample"


async def stream_answer(messages: list[dict]) -> AsyncIterator[str]:
    """Yield the model's answer a few words at a time."""
    config = chat_config()
    key = _key(config)
    if not key:
        # No key yet: stream a canned reply so the pipeline still works.
        reply = "This is a sample response, not an answer to your question. Configure the selected provider's key in the backend's local environment to enable model replies."
        for word in reply.split(" "):
            await asyncio.sleep(0.05)
            yield word + " "
        return
    openai = config["provider"] == "openai"
    if openai:
        payload = {
            "model": config["model"], "input": messages, "stream": True, "store": False,
            "max_output_tokens": config["max_output_tokens"],
            "instructions": "You are Vena, an independent study and daily-life guide focused on Silicon Valley and CSTU. You have no live web search or curated school knowledge base. Do not invent school policies, prices, requirements, or sources. Clearly acknowledge uncertainty and direct users to official sources for current requirements. Reply in the user's language.",
        }
    else:
        payload = {"model": config["model"], "messages": messages, "stream": True, "max_tokens": config["max_output_tokens"]}
    headers = {"Authorization": f"Bearer {key}"}
    completed = False
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            async with client.stream("POST", OPENAI_URL if openai else OPENROUTER_URL, json=payload, headers=headers) as r:
                if r.status_code in (401, 403):
                    raise ModelError("Model access was denied. Check the server's API key and model permissions.")
                if r.status_code in (402, 429):
                    raise ModelError("The model's credit or request limit was reached. Check API billing and limits.")
                if not r.is_success:
                    raise ModelError("The model service is unavailable. Please try again later.")
                async for line in r.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    if line[6:] == "[DONE]":
                        completed = True
                        break
                    event = json.loads(line[6:])
                    if "error" in event or event.get("type") in ("error", "response.failed", "response.incomplete"):
                        raise ModelError("The model could not complete the response. Please try again.")
                    if openai:
                        if event.get("type") == "response.completed":
                            completed = True
                        if event.get("type") in ("response.output_text.delta", "response.refusal.delta"):
                            yield event["delta"]
                    else:
                        choices = event.get("choices", [])
                        if choices and choices[0].get("delta", {}).get("content"):
                            yield choices[0]["delta"]["content"]
        if not completed:
            raise ModelError("The model response was interrupted. Please try again.")
    except (httpx.RequestError, ValueError, KeyError, TypeError):
        raise ModelError("Could not read a complete model response. Please try again.") from None
