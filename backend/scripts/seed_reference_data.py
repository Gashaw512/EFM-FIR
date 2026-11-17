"""Seed configurable reference data (idempotent). Run from backend/: python -m scripts.seed_reference_data

Only values given in the project specification are seeded. Branches and reporting
channels must be supplied by the bank. Existing reference rows are not rewritten.
"""
from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import FraudType, IncidentSource, IncidentStatus, Role
from app.services.rbac import sync_rbac

FRAUD_TYPES = [
    "Guarantee Commission Discrepancy", "Card Linkage Change", "Over Withdrawal Txn",
    "Unauthorized Cross Currency", "Social Engineering Fraud", "DR from No DR",
    "Unauthorized Digital Transaction", "Suspicious CHD Reversal",
]
# Only codes explicitly supplied as business-approved examples are seeded.
# Other existing types remain unconfigured until the records owner approves codes.
APPROVED_INCIDENT_TYPE_CODES = {
    "Social Engineering Fraud": "SC",
    "Guarantee Commission Discrepancy": "GC",
    "Unauthorized Digital Transaction": "UD",
}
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
                    values = {"name": name, "sort_order": i}
                    if model is FraudType:
                        values["code"] = APPROVED_INCIDENT_TYPE_CODES.get(name)
                    db.add(model(**values))
        existing = set(db.scalars(select(IncidentStatus.name)))
        for i, (name, terminal) in enumerate(STATUSES):
            if name not in existing:
                db.add(IncidentStatus(name=name, is_terminal=terminal, sort_order=i))
        existing = set(db.scalars(select(Role.name)))
        for name in ROLES:
            if name not in existing:
                db.add(Role(name=name))
        sync_rbac(db)
        db.commit()
    print("Reference data seeded.")


if __name__ == "__main__":
    seed()
