"""Provider-agnostic LLM client for OpenAI-compatible chat-completions APIs (Groq by default).

Groq, OpenAI, Together, OpenRouter, local Ollama etc. all speak this format,
so switching provider is an env change (LLM_PROVIDER / LLM_BASE_URL /
LLM_MODEL), not a code change. Tool calls use the standard `tools` schema.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field

import httpx
from django.conf import settings

log = logging.getLogger(__name__)

PROVIDERS = {
    # provider: (base_url, default model)
    "groq": ("https://api.groq.com/openai/v1", "openai/gpt-oss-120b"),
    "openai": ("https://api.openai.com/v1", ""),
}
RETRYABLE_STATUS = {408, 409, 429, 500, 502, 503, 504}
MAX_ATTEMPTS = 3
TIMEOUT_SECONDS = 45


class LLMError(Exception):
    """The model could not be reached or returned something unusable."""


class LLMNotConfigured(LLMError):
    pass


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: str  # raw JSON string, parsed by the caller so bad JSON becomes a tool error


@dataclass
class LLMReply:
    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)

    def as_message(self) -> dict:
        msg: dict = {"role": "assistant", "content": self.content or ""}
        if self.tool_calls:
            msg["tool_calls"] = [
                {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": c.arguments}}
                for c in self.tool_calls
            ]
        return msg


class LLMClient:
    def __init__(self, base_url: str, api_key: str, model: str):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        # One connection pool per client (= per chat turn): later calls reuse the TLS connection.
        self.http = httpx.Client(timeout=TIMEOUT_SECONDS)

    def chat(self, messages: list[dict], tools: list[dict] | None = None) -> LLMReply:
        body = {"model": self.model, "messages": messages, "temperature": 0}
        if tools:
            body["tools"] = tools
            body["tool_choice"] = "auto"
        data = self._post("/chat/completions", body)
        try:
            message = data["choices"][0]["message"]
        except (KeyError, IndexError, TypeError):
            raise LLMError("The model returned an unexpected response.")
        calls = [
            ToolCall(id=c["id"], name=c["function"]["name"], arguments=c["function"].get("arguments") or "{}")
            for c in message.get("tool_calls") or []
        ]
        return LLMReply(content=message.get("content") or "", tool_calls=calls)

    def _post(self, path: str, body: dict) -> dict:
        headers = {"Authorization": f"Bearer {self.api_key}"}
        last_error = "unknown error"
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                res = self.http.post(self.base_url + path, json=body, headers=headers)
            except httpx.HTTPError as exc:
                last_error = f"network error: {exc.__class__.__name__}"
            else:
                if res.status_code == 200:
                    return res.json()
                last_error = f"HTTP {res.status_code}: {res.text[:200]}"
                if res.status_code not in RETRYABLE_STATUS:
                    # Groq returns 400 "tool_use_failed" when the model writes a malformed
                    # tool call; that is worth one more try, other 4xx are not.
                    if not (res.status_code == 400 and "tool_use_failed" in res.text):
                        break
                retry_after = res.headers.get("retry-after")
                if retry_after and retry_after.replace(".", "").isdigit():
                    time.sleep(min(float(retry_after), 10))
                    continue
            if attempt < MAX_ATTEMPTS:
                time.sleep(2 ** (attempt - 1))  # 1s, 2s
        log.warning("LLM call failed: %s", last_error)
        raise LLMError(f"The language model is unavailable right now ({last_error.split(':')[0]}).")


def get_client() -> LLMClient:
    provider = settings.LLM_PROVIDER.lower()
    base_url, default_model = PROVIDERS.get(provider, ("", ""))
    base_url = settings.LLM_BASE_URL or base_url
    model = settings.LLM_MODEL or default_model
    if not settings.LLM_API_KEY:
        raise LLMNotConfigured("No LLM API key is set (LLM_API_KEY).")
    if not base_url or not model:
        raise LLMNotConfigured(f"Set LLM_BASE_URL and LLM_MODEL for provider '{provider}'.")
    return LLMClient(base_url, settings.LLM_API_KEY, model)
