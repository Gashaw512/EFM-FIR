"""Bounded, user-scoped ephemeral conversation context for the synthetic demo."""
from __future__ import annotations

from collections import OrderedDict
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
from threading import RLock
from typing import Iterator, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator

_TTL = timedelta(minutes=30)
_MAX_CONVERSATIONS = 200
_MAX_TURNS = 6
_MAX_CONTEXT_REFERENCES = 24
_CAPABILITIES = {
    "incident_count", "category_distribution", "region_distribution", "method_distribution",
    "financial_exposure", "period_comparison", "trend", "coordination_summary",
}
_FILTERS = {"category", "region", "department", "method", "channel", "period"}


class ReportingPeriod(BaseModel):
    model_config = ConfigDict(extra="forbid")
    start: date | None = None
    end: date | None = None


class ConversationContext(BaseModel):
    """Internal state used only to resolve a user's synthetic-demo follow-up."""

    model_config = ConfigDict(extra="forbid")
    conversation_id: UUID
    current_objective: str | None = Field(default=None, max_length=240)
    previous_question: str | None = Field(default=None, max_length=500)
    assistant_response_summary: str | None = Field(default=None, max_length=700)
    active_capability: str | None = None
    active_filters: dict[str, str] = Field(default_factory=dict)
    selected_period: ReportingPeriod | None = None
    selected_category: str | None = Field(default=None, max_length=80)
    selected_channel: str | None = Field(default=None, max_length=80)
    selected_region: str | None = Field(default=None, max_length=80)
    relevant_result_references: list[str] = Field(default_factory=list, max_length=_MAX_CONTEXT_REFERENCES)
    created_at: datetime
    updated_at: datetime
    expires_at: datetime

    @field_validator("active_capability")
    @classmethod
    def capability_is_allowlisted(cls, value: str | None) -> str | None:
        if value is not None and value not in _CAPABILITIES:
            raise ValueError("Unsupported conversation capability")
        return value

    @field_validator("active_filters")
    @classmethod
    def filters_are_bounded(cls, value: dict[str, str]) -> dict[str, str]:
        if len(value) > len(_FILTERS) or set(value) - _FILTERS:
            raise ValueError("Unsupported conversation filter")
        if any(not isinstance(item, str) or len(item) > 80 for item in value.values()):
            raise ValueError("Conversation filter is invalid")
        return value

    @field_validator("relevant_result_references")
    @classmethod
    def references_are_bounded_synthetic_ids(cls, values: list[str]) -> list[str]:
        if any(len(value) > 40 or not value.startswith(("SYN-EFM-", "SYN-REQ-")) for value in values):
            raise ValueError("Conversation references must be synthetic fixture references")
        return list(dict.fromkeys(values))[:_MAX_CONTEXT_REFERENCES]


class ConversationTurn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(max_length=500)
    answer_summary: str = Field(max_length=700)


class ConversationStore:
    """Conversation data is isolated by authenticated user and never persisted."""

    def __init__(self) -> None:
        self._lock = RLock()
        self._items: OrderedDict[tuple[str, UUID], dict] = OrderedDict()
        self._turn_locks: OrderedDict[tuple[str, UUID], RLock] = OrderedDict()

    @staticmethod
    def _new_context(conversation_id: UUID, now: datetime) -> ConversationContext:
        return ConversationContext(conversation_id=conversation_id, created_at=now, updated_at=now,
                                   expires_at=now + _TTL)

    def _purge_expired(self, now: datetime) -> None:
        expired = [key for key, value in self._items.items() if value["context"].expires_at <= now]
        for key in expired:
            self._items.pop(key, None)
            lock = self._turn_locks.get(key)
            if lock is not None and not lock.locked():
                self._turn_locks.pop(key, None)

    def _new(self, user_id: str, now: datetime) -> tuple[UUID, dict]:
        conversation_id = uuid4()
        key = (str(user_id), conversation_id)
        item = {"context": self._new_context(conversation_id, now), "turns": []}
        self._items[key] = item
        while len(self._items) > _MAX_CONVERSATIONS:
            expired_key, _ = self._items.popitem(last=False)
            lock = self._turn_locks.get(expired_key)
            if lock is not None and not lock.locked():
                self._turn_locks.pop(expired_key, None)
        return conversation_id, item

    def _get(self, user_id: str, conversation_id: UUID, now: datetime) -> dict:
        self._purge_expired(now)
        key = (str(user_id), conversation_id)
        item = self._items.get(key)
        if item is None:
            raise KeyError("Conversation is unavailable or has expired. Start a new conversation.")
        context = item["context"].model_copy(update={"updated_at": now, "expires_at": now + _TTL})
        item["context"] = context
        self._items.move_to_end(key)
        return item

    def load(self, user_id: str, conversation_id: UUID | None) -> tuple[UUID, list[dict]]:
        """Compatibility view for existing callers; turns are strictly bounded."""
        now = datetime.now(UTC)
        with self._lock:
            if conversation_id is None:
                conversation_id, item = self._new(user_id, now)
            else:
                item = self._get(user_id, conversation_id, now)
            return conversation_id, [turn.model_dump(mode="json") for turn in item["turns"]]

    def load_context(self, user_id: str, conversation_id: UUID) -> ConversationContext:
        now = datetime.now(UTC)
        with self._lock:
            return self._get(user_id, conversation_id, now)["context"].model_copy(deep=True)

    def append(self, user_id: str, conversation_id: UUID, question: str, answer: str,
               context: ConversationContext | None = None) -> None:
        now = datetime.now(UTC)
        key = (str(user_id), conversation_id)
        with self._lock:
            item = self._get(user_id, conversation_id, now)
            item["turns"].append(ConversationTurn(question=question[:500], answer_summary=answer[:700]))
            item["turns"] = item["turns"][-_MAX_TURNS:]
            if context is not None:
                # Identity and lifetime metadata are owned by the store, never by model output.
                values = context.model_dump()
                values.update(conversation_id=conversation_id, created_at=item["context"].created_at,
                              updated_at=now, expires_at=now + _TTL)
                item["context"] = ConversationContext.model_validate(values)
            else:
                item["context"] = item["context"].model_copy(update={
                    "previous_question": question[:500], "assistant_response_summary": answer[:700],
                    "updated_at": now, "expires_at": now + _TTL,
                })
            self._items.move_to_end(key)

    @contextmanager
    def serialize_turn(self, user_id: str, conversation_id: UUID) -> Iterator[None]:
        """Serialize inference turns for one conversation without blocking other users."""
        key = (str(user_id), conversation_id)
        with self._lock:
            lock = self._turn_locks.setdefault(key, RLock())
            self._turn_locks.move_to_end(key)
        with lock:
            yield

    def clear(self, user_id: str, conversation_id: UUID) -> bool:
        key = (str(user_id), conversation_id)
        with self._lock:
            turn_lock = self._turn_locks.get(key)
        if turn_lock is not None:
            with turn_lock:
                with self._lock:
                    removed = self._items.pop(key, None) is not None
                    self._turn_locks.pop(key, None)
                    return removed
        with self._lock:
            return self._items.pop(key, None) is not None


conversations = ConversationStore()
