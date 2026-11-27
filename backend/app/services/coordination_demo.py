"""Process-local, synthetic departmental requests for demonstration only."""
from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from copy import deepcopy
from threading import RLock
from uuid import uuid4

from app.services.intelligence_demo_config import get_demo_config
from app.services.business_time import business_date

LOCK = RLock()
DEPARTMENTS = list(get_demo_config()["departments"])
PRIORITIES = set(get_demo_config()["priorities"])
STATUSES = {item.casefold().replace(" ", "_"): item for item in get_demo_config()["coordination_statuses"]}
_requests: list[dict] = []


def reset() -> list[dict]:
    today = business_date()
    with LOCK:
        _requests.clear()
        _requests.extend([
            {"id": "SYN-REQ-001", "incident_reference": "SYN-EFM-017", "department": "Digital Banking", "subject": "Review account access sequence", "description": "Synthetic request to review the recorded access sequence and provide a control observation.", "due_date": (today - timedelta(days=2)).isoformat(), "priority": "High", "status": STATUSES["in_progress"], "response": None, "created_by": "synthetic-fixture", "history": [{"at": datetime.now(UTC).isoformat(), "event": "Seeded demonstration request"}]},
            {"id": "SYN-REQ-002", "incident_reference": "SYN-EFM-019", "department": "Card Services", "subject": "Confirm card channel controls", "description": "Synthetic request for a summary of relevant card channel controls.", "due_date": (today + timedelta(days=5)).isoformat(), "priority": "Normal", "status": STATUSES["submitted"], "response": None, "created_by": "synthetic-fixture", "history": [{"at": datetime.now(UTC).isoformat(), "event": "Seeded demonstration request"}]},
        ])
        return list(_requests)


def list_requests() -> list[dict]:
    with LOCK:
        if not _requests:
            reset()
        today = business_date()
        return [public_request({**item, "overdue": item["status"] != STATUSES["closed"] and date.fromisoformat(item["due_date"]) < today}) for item in _requests]


def public_request(item: dict) -> dict:
    """Return a detached API-safe representation without internal creator IDs."""
    result = deepcopy(item)
    result.pop("created_by", None)
    for event in result.get("history", []):
        event.pop("actor_id", None)
    return result


def _get(request_id: str) -> dict:
    item = next((entry for entry in _requests if entry["id"] == request_id), None)
    if item is None:
        raise KeyError("Demonstration request was not found.")
    return item


def create(*, incident_reference: str, department: str, subject: str, description: str, due_date: date, priority: str, created_by: str) -> dict:
    if incident_reference not in {f"SYN-EFM-{index:03d}" for index in range(1, 23)}:
        raise ValueError("Select an incident from the synthetic demonstration fixture.")
    if department not in DEPARTMENTS or priority not in PRIORITIES:
        raise ValueError("Choose an available demonstration department and priority.")
    if not subject.strip() or not description.strip():
        raise ValueError("Enter a subject and request description.")
    item = {"id": f"SYN-REQ-{uuid4().hex[:8].upper()}", "incident_reference": incident_reference, "department": department,
            "subject": subject.strip(), "description": description.strip(), "due_date": due_date.isoformat(), "priority": priority,
            "status": STATUSES["draft"], "response": None, "created_by": created_by, "history": []}
    with LOCK:
        _requests.append(item)
    return item


def transition(request_id: str, action: str, *, actor_id: str, response: str | None = None, note: str | None = None, department: str | None = None) -> dict:
    with LOCK:
        item = _get(request_id)
        previous_department = item["department"]
        if action in {"review", "clarify", "close"} and item.get("created_by") == actor_id:
            raise PermissionError("A request creator cannot review, return for clarification, or close their own request.")
        allowed = {
            "submit": ({STATUSES["draft"], STATUSES["reopened"]}, STATUSES["submitted"]),
            "start": ({STATUSES["submitted"]}, STATUSES["in_progress"]),
            "respond": ({STATUSES["in_progress"], STATUSES["clarification_requested"]}, STATUSES["response_submitted"]),
            "review": ({STATUSES["response_submitted"]}, STATUSES["reviewed"]),
            "clarify": ({STATUSES["response_submitted"]}, STATUSES["clarification_requested"]),
            "close": ({STATUSES["reviewed"]}, STATUSES["closed"]),
            "reopen": ({STATUSES["closed"], STATUSES["reviewed"]}, STATUSES["reopened"]),
        }
        if action == "reassign":
            if item["status"] == STATUSES["closed"]:
                raise ValueError("A closed request must be reopened before reassignment.")
            if department not in DEPARTMENTS:
                raise ValueError("Choose an available demonstration department.")
            item["department"] = department
        else:
            if action not in allowed or item["status"] not in allowed[action][0]:
                raise ValueError("This action is not available for the request's current status.")
            item["status"] = allowed[action][1]
        if response is not None:
            item["response"] = response.strip()
        event = {"at": datetime.now(UTC).isoformat(), "event": action.replace("_", " ").title(), "actor_id": actor_id, "note": (note or "")[:300]}
        if action == "reassign":
            event.update({"previous_department": previous_department, "new_department": department})
        item["history"].append(event)
        return item


def escalation_draft(request_id: str) -> dict:
    item = _get(request_id)
    return {"request_reference": item["id"], "recipient_department": item["department"],
            "subject": f"Follow-up: {item['subject']}",
            "draft": f"Please provide an update on {item['id']} linked to {item['incident_reference']}. The requested due date was {item['due_date']}. Please review the outstanding request and advise on the expected response date.",
            "status": "Draft only; human review and approval required."}


reset()
