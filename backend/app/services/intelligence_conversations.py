"""Short-lived, process-local conversation context for the synthetic demo."""
from __future__ import annotations

from collections import OrderedDict
from datetime import UTC, datetime, timedelta
import re
from threading import RLock
from uuid import UUID, uuid4

_TTL = timedelta(minutes=30)
_MAX_CONVERSATIONS = 200
_MAX_TURNS = 6
_FOLLOWUP_CUES = re.compile(
    r"\b(?:what about|how about|why is that|why does that|why|how so|what else|what should i|tell me more|"
    r"explain that|those incidents|that category|that department|same category|same region|"
    r"the previous period|the same period|and then|what about the same)\b",
    re.IGNORECASE,
)


def looks_like_followup(question: str) -> bool:
    return bool(_FOLLOWUP_CUES.search(question))


class ConversationStore:
    """Conversation data is isolated by authenticated user and never persisted."""

    def __init__(self) -> None:
        self._lock = RLock()
        self._items: OrderedDict[tuple[str, UUID], dict] = OrderedDict()

    def _purge_expired(self, now: datetime) -> None:
        expired = [key for key, value in self._items.items() if value["updated_at"] + _TTL <= now]
        for key in expired:
            self._items.pop(key, None)

    def load(self, user_id: str, conversation_id: UUID | None) -> tuple[UUID, list[dict]]:
        now = datetime.now(UTC)
        with self._lock:
            self._purge_expired(now)
            if conversation_id is None:
                conversation_id = uuid4()
                key = (str(user_id), conversation_id)
                self._items[key] = {"updated_at": now, "turns": []}
                while len(self._items) > _MAX_CONVERSATIONS:
                    self._items.popitem(last=False)
                return conversation_id, []
            key = (str(user_id), conversation_id)
            item = self._items.get(key)
            if item is None:
                raise KeyError("Conversation is unavailable or has expired. Start a new conversation.")
            item["updated_at"] = now
            self._items.move_to_end(key)
            return conversation_id, [dict(turn) for turn in item["turns"]]

    def append(self, user_id: str, conversation_id: UUID, question: str, answer: str) -> None:
        now = datetime.now(UTC)
        key = (str(user_id), conversation_id)
        with self._lock:
            self._purge_expired(now)
            item = self._items.get(key)
            if item is None:
                raise KeyError("Conversation is unavailable or has expired. Start a new conversation.")
            item["turns"].append({"question": question[:500], "answer": answer[:1200]})
            item["turns"] = item["turns"][-_MAX_TURNS:]
            item["updated_at"] = now
            self._items.move_to_end(key)

    def clear(self, user_id: str, conversation_id: UUID) -> bool:
        with self._lock:
            return self._items.pop((str(user_id), conversation_id), None) is not None


conversations = ConversationStore()
