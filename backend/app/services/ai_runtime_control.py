"""Small shared-file switch for the optional local synthetic AI runtime.

Every worker reads the same file on each request; atomic replacement prevents
workers from observing partial JSON and avoids process-local toggle divergence.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from threading import RLock

from app.core.config import Settings, get_settings

_LOCK = RLock()


def read_requested(settings: Settings | None = None) -> tuple[bool, bool]:
    """Return (requested state, state-file error); missing file uses env default."""
    config = settings or get_settings()
    path = config.ai_runtime_state_path
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        requested = raw.get("requested_enabled") if isinstance(raw, dict) else None
        if type(requested) is not bool:
            return False, True
        return requested, False
    except FileNotFoundError:
        return bool(config.ai_enabled), False
    except (OSError, ValueError, TypeError):
        return False, True


def write_requested(enabled: bool, settings: Settings | None = None) -> bool:
    """Persist the requested state with a same-directory atomic replacement.

    Returns the previous requested state. The configured path is server-side;
    no API argument can select a path or write arbitrary content.
    """
    if type(enabled) is not bool:
        raise ValueError("AI requested state must be boolean")
    config = settings or get_settings()
    path: Path = config.ai_runtime_state_path
    with _LOCK:
        previous, state_error = read_requested(config)
        if state_error:
            raise OSError("AI runtime state is unreadable; administrator review is required")
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps({"requested_enabled": enabled}, separators=(",", ":")) + "\n"
        descriptor, temporary = tempfile.mkstemp(prefix=".ai-runtime-", suffix=".tmp", dir=path.parent)
        try:
            if os.name == "posix":
                os.fchmod(descriptor, 0o600)
            with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
            if os.name == "posix":
                os.chmod(path, 0o600)
        except Exception:
            try:
                os.close(descriptor)
            except OSError:
                pass
            try:
                os.unlink(temporary)
            except OSError:
                pass
            raise
    return previous
