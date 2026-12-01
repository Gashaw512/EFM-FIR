"""Server-side inference provider boundary. Ollama is the only implementation today."""
from __future__ import annotations

import json
import logging
import platform
import ctypes
from dataclasses import dataclass
from pathlib import Path
from threading import BoundedSemaphore
from time import monotonic
from typing import Callable, Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request

from app.core.config import Settings


OpenConnection = Callable[..., object]
_CHAT_GATE = BoundedSemaphore(1)
_LOGGER = logging.getLogger(__name__)
MIN_FREE_MEMORY_BYTES = 2 * 1024 ** 3


def available_memory_bytes() -> int | None:
    """Return OS-reported available physical memory, or None when unsupported."""
    if platform.system() == "Windows":
        class MemoryStatus(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        value = MemoryStatus()
        value.dwLength = ctypes.sizeof(value)
        try:
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(value)):
                return int(value.ullAvailPhys)
        except (AttributeError, OSError):
            return None
        return None
    if platform.system() == "Linux":
        try:
            for line in Path("/proc/meminfo").read_text(encoding="ascii").splitlines():
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) * 1024
        except (OSError, ValueError, IndexError):
            return None
    return None


@dataclass(frozen=True)
class ProviderHealth:
    provider: str
    endpoint_available: bool
    model_available: bool
    model_version: str | None
    latency_ms: int | None


@dataclass(frozen=True)
class ProviderCall:
    """Sanitized result of one bounded provider call; never includes provider text on failure."""

    status: str
    content: str | None
    latency_ms: int


class AIProvider(Protocol):
    name: str

    def chat(self, messages: list[dict[str, str]], *, json_schema: dict | None = None) -> str | None: ...
    def chat_result(self, messages: list[dict[str, str]], *, json_schema: dict | None = None) -> ProviderCall: ...
    def health(self) -> ProviderHealth: ...


class OllamaProvider:
    """Bounded loopback-only chat adapter; it receives no DB/session objects."""

    name = "ollama"

    def __init__(self, settings: Settings, open_connection: OpenConnection):
        self.settings = settings
        self._open = open_connection

    def chat(self, messages: list[dict[str, str]], *, json_schema: dict | None = None) -> str | None:
        return self.chat_result(messages, json_schema=json_schema).content

    def chat_result(self, messages: list[dict[str, str]], *, json_schema: dict | None = None) -> ProviderCall:
        if not _CHAT_GATE.acquire(blocking=False):
            _LOGGER.warning("Local model request was not started because the inference slot is busy")
            return ProviderCall("provider_error", None, 0)
        started = monotonic()
        status = "provider_error"
        content: str | None = None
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
            if not isinstance(result, dict) or result.get("error"):
                status = "provider_error"
                _LOGGER.warning("Local model returned an unsuccessful provider response")
            else:
                message = result.get("message")
                candidate = message.get("content") if isinstance(message, dict) else None
                if isinstance(candidate, str) and candidate.strip():
                    content = candidate.strip()
                    status = "provider_response"
                else:
                    status = "invalid_model_output"
                    _LOGGER.warning("Local model returned an empty or invalid response body")
        except TimeoutError:
            status = "provider_timeout"
            _LOGGER.warning("Local model request timed out")
        except (HTTPError, URLError, OSError):
            status = "provider_error"
            _LOGGER.warning("Local model request failed at the transport layer")
        except (ValueError, TypeError, AttributeError, json.JSONDecodeError):
            status = "provider_error"
            _LOGGER.warning("Local model response could not be parsed")
        finally:
            elapsed_ms = int((monotonic() - started) * 1000)
            _CHAT_GATE.release()
        return ProviderCall(status, content, elapsed_ms)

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
