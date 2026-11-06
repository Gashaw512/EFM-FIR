"""Seed configurable reference data (idempotent). Run from backend/: python -m scripts.seed_reference_data

Only values given in the project specification are seeded. Branches, the official
Incident ID rule and template dropdowns must be supplied by the bank.
"""
from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import FraudType, IncidentSource, IncidentStatus, Role, SystemSetting
from app.services.rbac import sync_rbac

FRAUD_TYPES = [
    "Guarantee Commission Discrepancy", "Card Linkage Change", "Over Withdrawal Txn",
    "Unauthorized Cross Currency", "Social Engineering Fraud", "DR from No DR",
    "Unauthorized Digital Transaction", "Suspicious CHD Reversal",
]
SOURCES = [
    "Clari5 Identified", "Customer Reported", "Branch Reported", "Staff Reported",
    "Internal Audit", "External Audit", "EFM Manual Identification",
    "Regulatory or Law Enforcement Referral", "Other",
]
STATUSES = [
    ("Draft", False), ("Submitted", False), ("Under Review", False), ("Under Investigation", False),
    ("Pending Approval", False), ("Closed", True), ("Rejected", True), ("Reopened", False),
]
ROLES = ["System Administrator", "EFM Manager", "EFM Supervisor", "EFM Officer", "Read-Only EFM User"]


def seed() -> None:
    with SessionLocal() as db:
        for model, names in ((FraudType, FRAUD_TYPES), (IncidentSource, SOURCES)):
            existing = set(db.scalars(select(model.name)))
            for i, name in enumerate(names):
                if name not in existing:
                    db.add(model(name=name, sort_order=i))
        existing = set(db.scalars(select(IncidentStatus.name)))
        for i, (name, terminal) in enumerate(STATUSES):
            if name not in existing:
                db.add(IncidentStatus(name=name, is_terminal=terminal, sort_order=i))
        existing = set(db.scalars(select(Role.name)))
        for name in ROLES:
            if name not in existing:
                db.add(Role(name=name))
        if db.get(SystemSetting, "incident_id_format") is None:
            db.add(SystemSetting(
                key="incident_id_format", value="{prefix}-{year}-{seq}",
                description="Placeholder format until the bank's official rule is provided",
            ))
        sync_rbac(db)
        db.commit()
    print("Reference data seeded.")


if __name__ == "__main__":
    seed()
