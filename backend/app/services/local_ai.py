"""Optional loopback-only Ollama summarizer. It receives aggregates, never DB access."""
from __future__ import annotations

import ipaddress
import json
from urllib.error import URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

from app.core.config import get_settings


class _NoRedirect(HTTPRedirectHandler):
    """Keep an approved loopback inference call from redirecting to another host."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_opener = build_opener(_NoRedirect)


def _open(request: Request, timeout: int):
    return _opener.open(request, timeout=timeout)


def _loopback_url(value: str) -> bool:
    try:
        parsed = urlparse(value)
        if parsed.scheme != "http" or not parsed.hostname:
            return False
        if parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path not in {"", "/"}:
            return False
        if parsed.hostname.casefold() == "localhost":
            return True
        return ipaddress.ip_address(parsed.hostname).is_loopback
    except ValueError:
        return False


def status() -> dict:
    settings = get_settings()
    configured = settings.ai_enabled and settings.ai_provider.casefold() == "ollama" and _loopback_url(settings.ai_base_url)
    available = False
    if configured:
        try:
            request = Request(settings.ai_base_url.rstrip("/") + "/api/tags", method="GET")
            with _open(request, timeout=min(settings.ai_timeout, 2)) as response:
                available = response.status == 200
        except (URLError, TimeoutError, OSError, ValueError):
            available = False
    return {"enabled": configured, "available": available, "provider": "ollama" if configured else None,
            "model": settings.ai_model if configured else None,
            "status": "local_model_available" if available else "deterministic_fallback",
            "message": "Local model summaries are optional; deterministic analysis remains authoritative."}


def summarize(evidence: dict) -> str | None:
    settings = get_settings()
    if not settings.ai_enabled or settings.ai_provider.casefold() != "ollama" or not _loopback_url(settings.ai_base_url):
        return None
    payload = {"model": settings.ai_model, "stream": False,
               "prompt": "Rewrite the following verified synthetic analytics as a concise management summary. Use only supplied facts. Do not infer causation or add figures. State when evidence is limited.\n" + json.dumps(evidence, ensure_ascii=False),
               "options": {"num_predict": settings.ai_max_output_tokens}}
    request = Request(settings.ai_base_url.rstrip("/") + "/api/generate", data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json"}, method="POST")
    try:
        with _open(request, timeout=settings.ai_timeout) as response:
            result = json.loads(response.read(200_000))
        text = result.get("response")
        return text.strip()[:12_000] if isinstance(text, str) and text.strip() else None
    except (URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError):
        return None
