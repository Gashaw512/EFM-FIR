"""Add configurable fraud-type incident codes and retry-safe registration keys.

Revision ID: 0006
Revises: 0005

Existing fraud categories/types remain unconfigured until an authorized records administrator
enters an approved code. Existing incident references are never rewritten.
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect
from sqlalchemy.dialects import postgresql

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()

    def add_column(table: str, column: sa.Column) -> None:
        if column.name not in {item["name"] for item in inspect(bind).get_columns(table)}:
            op.add_column(table, column)

    def add_unique(table: str, name: str, columns: list[str]) -> None:
        if name not in {item.get("name") for item in inspect(bind).get_unique_constraints(table)}:
            op.create_unique_constraint(name, table, columns)

    def add_check(table: str, name: str, expression: str) -> None:
        # The model's explicit names already include the table prefix, and the configured
        # `ck` convention adds it again. Check both the explicit and rendered names; the
        # rendered name is what live-metadata installs already created and what this call
        # will create on the frozen baseline.
        rendered = f"ck_{table}_{name}"
        existing = {item.get("name") for item in inspect(bind).get_check_constraints(table)}
        if name in existing or rendered in existing:
            return
        op.create_check_constraint(name, table, expression)

    add_column("fraud_types", sa.Column("code", sa.String(length=10), nullable=True))
    add_column("fraud_types", sa.Column("description", sa.Text(), nullable=True))
    add_column("fraud_types", sa.Column("next_incident_sequence", sa.BigInteger(), server_default="1", nullable=False))
    add_unique("fraud_types", "uq_fraud_types_code", ["code"])
    add_check("fraud_types", "ck_fraud_types_code_format", "code IS NULL OR code ~ '^[A-Z0-9]{2,10}$'")
    add_check("fraud_types", "ck_fraud_types_next_incident_sequence_positive", "next_incident_sequence >= 1")
    add_column("incidents", sa.Column("registration_request_id", postgresql.UUID(as_uuid=True), nullable=True))
    add_column("incidents", sa.Column("registration_payload_hash", sa.String(length=64), nullable=True))
    add_unique("incidents", "uq_incidents_registration_request_id", ["registration_request_id"])


def downgrade() -> None:
    raise RuntimeError("Revision 0006 is forward-only; preserve allocated references and idempotency records.")
