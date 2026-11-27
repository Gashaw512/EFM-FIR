"""Server-side inference provider boundary. Ollama is the only implementation today."""
from __future__ import annotations

import json
from dataclasses import dataclass
from threading import BoundedSemaphore
from time import monotonic
from typing import Callable, Protocol
from urllib.error import URLError
from urllib.request import Request

from app.core.config import Settings


OpenConnection = Callable[..., object]
_CHAT_GATE = BoundedSemaphore(1)


@dataclass(frozen=True)
class ProviderHealth:
    provider: str
    endpoint_available: bool
    model_available: bool
    model_version: str | None
    latency_ms: int | None


class AIProvider(Protocol):
    name: str

    def chat(self, messages: list[dict[str, str]], *, json_schema: dict | None = None) -> str | None: ...
    def health(self) -> ProviderHealth: ...


class OllamaProvider:
    """Bounded loopback-only chat adapter; it receives no DB/session objects."""

    name = "ollama"

    def __init__(self, settings: Settings, open_connection: OpenConnection):
        self.settings = settings
        self._open = open_connection

    def chat(self, messages: list[dict[str, str]], *, json_schema: dict | None = None) -> str | None:
        if not _CHAT_GATE.acquire(blocking=False):
            return None
        started = monotonic()
        try:
            payload: dict = {
                "model": self.settings.ai_model,
                "stream": False,
                "think": False,
                "messages": messages,
                "options": {"num_predict": self.settings.ai_max_output_tokens, "temperature": 0},
            }
            if json_schema is not None:
                payload["format"] = json_schema
            request = Request(self.settings.ai_base_url.rstrip("/") + "/api/chat",
                              data=json.dumps(payload).encode("utf-8"),
                              headers={"Content-Type": "application/json"}, method="POST")
            with self._open(request, timeout=self.settings.ai_timeout) as response:
                result = json.loads(response.read(200_000))
            message = result.get("message")
            content = message.get("content") if isinstance(message, dict) else None
            return content.strip() if isinstance(content, str) and content.strip() else None
        except (URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError):
            return None
        finally:
            _ = int((monotonic() - started) * 1000)
            _CHAT_GATE.release()

    def health(self) -> ProviderHealth:
        started = monotonic()
        try:
            request = Request(self.settings.ai_base_url.rstrip("/") + "/api/tags", method="GET")
            with self._open(request, timeout=min(self.settings.ai_timeout, 2)) as response:
                if response.status != 200:
                    return ProviderHealth(self.name, False, False, None, int((monotonic() - started) * 1000))
                payload = json.loads(response.read(200_000))
            model = next((item for item in payload.get("models", [])
                          if isinstance(item, dict) and item.get("name") == self.settings.ai_model), None)
            digest = model.get("digest") if isinstance(model, dict) else None
            version = digest[:16] if isinstance(digest, str) and digest else None
            return ProviderHealth(self.name, True, model is not None, version,
                                  int((monotonic() - started) * 1000))
        except (URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError):
            return ProviderHealth(self.name, False, False, None, int((monotonic() - started) * 1000))


def provider_for(settings: Settings, open_connection: OpenConnection) -> AIProvider | None:
    if settings.ai_provider.casefold() != "ollama":
        return None
    return OllamaProvider(settings, open_connection)
