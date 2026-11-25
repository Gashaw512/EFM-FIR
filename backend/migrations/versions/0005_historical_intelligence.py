"""Add protected entity, victim, and historical indicator support.

Revision ID: 0005
Revises: 0004

Forward-only by design. Existing records and prior migrations are preserved.
"""
import uuid

import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect
from sqlalchemy.dialects.postgresql import UUID

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def _add_column(table: str, column: sa.Column) -> None:
    if column.name not in {c["name"] for c in inspect(op.get_bind()).get_columns(table)}:
        op.add_column(table, column)


def _add_constraint(table: str, name: str, *conditions: str, not_valid: bool = False) -> None:
    existing = {c.get("name") for c in inspect(op.get_bind()).get_check_constraints(table)}
    expected = f"ck_{table}_{name}"
    if expected not in existing and name not in existing:
        expression = " AND ".join(f"({condition})" for condition in conditions)
        if not_valid:
            op.get_bind().exec_driver_sql(f'ALTER TABLE "{table}" ADD CONSTRAINT "{expected}" CHECK ({expression}) NOT VALID')
        else:
            op.create_check_constraint(name, table, expression)


def _add_index(table: str, name: str, column: str) -> None:
    if name not in {i["name"] for i in inspect(op.get_bind()).get_indexes(table)}:
        op.create_index(name, table, [column])


# Frozen DDL for tables introduced by this revision. Do not import live model tables here:
# a later model edit must not change what an upgrade from 0004 creates.
_NEW_TABLES = {
    "historical_indicators": (
        """CREATE TABLE historical_indicators (
            indicator_type VARCHAR(40) NOT NULL,
            value_encrypted BYTEA NOT NULL,
            lookup_hmac VARCHAR(64) NOT NULL,
            first_observed_date DATE,
            last_observed_date DATE,
            created_by_id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
            id UUID NOT NULL,
            CONSTRAINT pk_historical_indicators PRIMARY KEY (id),
            CONSTRAINT uq_historical_indicator_type_hmac UNIQUE (indicator_type, lookup_hmac),
            CONSTRAINT fk_historical_indicators_created_by_id_app_users
                FOREIGN KEY (created_by_id) REFERENCES app_users (id)
        )""",
        "CREATE INDEX ix_historical_indicators_lookup_hmac ON historical_indicators (lookup_hmac)",
    ),
    "incident_indicators": (
        """CREATE TABLE incident_indicators (
            incident_id UUID NOT NULL,
            indicator_id UUID NOT NULL,
            role VARCHAR(100),
            created_by_id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
            CONSTRAINT pk_incident_indicators PRIMARY KEY (incident_id, indicator_id),
            CONSTRAINT fk_incident_indicators_incident_id_incidents
                FOREIGN KEY (incident_id) REFERENCES incidents (id) ON DELETE CASCADE,
            CONSTRAINT fk_incident_indicators_indicator_id_historical_indicators
                FOREIGN KEY (indicator_id) REFERENCES historical_indicators (id) ON DELETE CASCADE,
            CONSTRAINT fk_incident_indicators_created_by_id_app_users
                FOREIGN KEY (created_by_id) REFERENCES app_users (id)
        )""",
        "CREATE INDEX ix_incident_indicators_indicator_id ON incident_indicators (indicator_id)",
    ),
    "entity_indicators": (
        """CREATE TABLE entity_indicators (
            entity_id UUID NOT NULL,
            indicator_id UUID NOT NULL,
            CONSTRAINT pk_entity_indicators PRIMARY KEY (entity_id, indicator_id),
            CONSTRAINT fk_entity_indicators_entity_id_entities
                FOREIGN KEY (entity_id) REFERENCES entities (id) ON DELETE CASCADE,
            CONSTRAINT fk_entity_indicators_indicator_id_historical_indicators
                FOREIGN KEY (indicator_id) REFERENCES historical_indicators (id) ON DELETE CASCADE
        )""",
        "CREATE INDEX ix_entity_indicators_indicator_id ON entity_indicators (indicator_id)",
    ),
    "victim_indicators": (
        """CREATE TABLE victim_indicators (
            victim_id UUID NOT NULL,
            indicator_id UUID NOT NULL,
            CONSTRAINT pk_victim_indicators PRIMARY KEY (victim_id, indicator_id),
            CONSTRAINT fk_victim_indicators_victim_id_victims
                FOREIGN KEY (victim_id) REFERENCES victims (id) ON DELETE CASCADE,
            CONSTRAINT fk_victim_indicators_indicator_id_historical_indicators
                FOREIGN KEY (indicator_id) REFERENCES historical_indicators (id) ON DELETE CASCADE
        )""",
        "CREATE INDEX ix_victim_indicators_indicator_id ON victim_indicators (indicator_id)",
    ),
    "entity_association_history": (
        """CREATE TABLE entity_association_history (
            incident_id UUID NOT NULL,
            entity_id UUID NOT NULL,
            previous_status VARCHAR(20),
            new_status VARCHAR(20) NOT NULL,
            reason TEXT NOT NULL,
            evidence_reference VARCHAR(255),
            changed_by_id UUID NOT NULL,
            changed_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
            id UUID NOT NULL,
            CONSTRAINT pk_entity_association_history PRIMARY KEY (id),
            CONSTRAINT fk_entity_association_history_incident_id_incidents
                FOREIGN KEY (incident_id) REFERENCES incidents (id) ON DELETE CASCADE,
            CONSTRAINT fk_entity_association_history_entity_id_entities
                FOREIGN KEY (entity_id) REFERENCES entities (id) ON DELETE CASCADE,
            CONSTRAINT fk_entity_association_history_changed_by_id_app_users
                FOREIGN KEY (changed_by_id) REFERENCES app_users (id)
        )""",
        "CREATE INDEX ix_entity_association_history_entity_id ON entity_association_history (entity_id)",
        "CREATE INDEX ix_entity_association_history_incident_id ON entity_association_history (incident_id)",
    ),
}


def _create_new_tables() -> None:
    existing = set(inspect(op.get_bind()).get_table_names())
    for table, statements in _NEW_TABLES.items():
        if table in existing:
            continue
        for statement in statements:
            op.execute(statement)
        existing.add(table)


def upgrade() -> None:
    _add_column("incident_entities", sa.Column("association_status", sa.String(20), nullable=False, server_default="Reported"))
    _add_column("incident_entities", sa.Column("source", sa.String(255), nullable=True))
    _add_column("incident_entities", sa.Column("evidence_reference", sa.String(255), nullable=True))
    _add_column("incident_entities", sa.Column("confidence", sa.Numeric(5, 2), nullable=True))
    _add_column("incident_entities", sa.Column("reviewed_by_id", UUID(as_uuid=True), sa.ForeignKey("app_users.id"), nullable=True))
    _add_column("incident_entities", sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True))
    _add_column("incident_entities", sa.Column("review_reason", sa.Text(), nullable=True))
    _add_column("entity_identifiers", sa.Column("is_current", sa.Boolean(), nullable=False, server_default=sa.true()))
    _add_constraint("incident_entities", "entity_confidence_range", "confidence IS NULL OR (confidence >= 0 AND confidence <= 100)")
    _add_constraint("incident_entities", "entity_association_status_valid", "association_status IN ('Suspected', 'Confirmed', 'Reported', 'Unknown', 'Cleared')")
    _add_index("incident_entities", "ix_incident_entities_association_status", "association_status")
    _add_column("victims", sa.Column("customer_reference_encrypted", sa.LargeBinary(), nullable=True))
    _add_column("victims", sa.Column("customer_reference_hmac", sa.String(64), nullable=True))
    _add_column("victims", sa.Column("email_encrypted", sa.LargeBinary(), nullable=True))
    _add_column("victims", sa.Column("email_hmac", sa.String(64), nullable=True))
    _add_column("victims", sa.Column("address_encrypted", sa.LargeBinary(), nullable=True))
    _add_column("victims", sa.Column("contact_reference_encrypted", sa.LargeBinary(), nullable=True))
    _add_column("victims", sa.Column("internal_notes_encrypted", sa.LargeBinary(), nullable=True))
    _add_column("incident_victims", sa.Column("currency", sa.String(3), nullable=True))
    _add_index("victims", "ix_victims_customer_reference_hmac", "customer_reference_hmac")
    _add_index("victims", "ix_victims_email_hmac", "email_hmac")
    _add_index("entity_identifiers", "ix_entity_identifiers_is_current", "is_current")
    _add_constraint("incident_victims", "victim_exposure_nonneg", "reported_exposure IS NULL OR reported_exposure >= 0", not_valid=True)
    _add_constraint("incident_victims", "victim_loss_nonneg", "actual_loss IS NULL OR actual_loss >= 0", not_valid=True)
    _add_constraint("incident_victims", "victim_recovery_nonneg", "recovered_amount IS NULL OR recovered_amount >= 0", not_valid=True)
    _add_constraint("incident_victims", "victim_recovery_within_loss", "recovered_amount IS NULL OR actual_loss IS NULL OR recovered_amount <= actual_loss", not_valid=True)

    _create_new_tables()

    bind = op.get_bind()
    permissions = {
        "entity.view": "View masked entity profiles and incident associations",
        "entity.sensitive.view": "View decrypted entity profile identifiers",
        "entity.create": "Create entity profiles and incident associations",
        "entity.edit": "Edit entity profiles and associations",
        "entity.review": "Review entity association status and supporting evidence",
        "victim.view": "View masked victim profiles and incident relationships",
        "victim.sensitive.view": "View decrypted victim personal information",
        "victim.search": "Search victims using protected exact-match identifiers",
        "victim.create": "Create victim profiles and incident associations",
        "victim.edit": "Edit victim profiles and associations",
        "victim.review": "Review victim claim and notification status",
        "indicator.search": "Search historical indicators using protected exact matches",
        "indicator.create": "Register and associate historical indicators",
        "indicator.reveal": "View complete historical indicator values",
    }
    roles = {name: role_id for role_id, name in bind.execute(sa.text("SELECT id, name FROM roles"))}
    permission_ids = {}
    for code, description in permissions.items():
        found = bind.execute(sa.text("SELECT id FROM permissions WHERE code=:code"), {"code": code}).scalar_one_or_none()
        if found is None:
            found = uuid.uuid4()
            bind.execute(sa.text("INSERT INTO permissions (id, code, description) VALUES (:id, :code, :description)"),
                         {"id": found, "code": code, "description": description})
        permission_ids[code] = found

    grants = {
        "EFM Officer": ["entity.view", "entity.sensitive.view", "entity.create", "entity.edit", "victim.search", "victim.create", "indicator.search", "indicator.create"],
        "EFM Supervisor": ["entity.view", "entity.sensitive.view", "entity.create", "entity.edit", "entity.review", "victim.view", "victim.sensitive.view", "victim.search", "victim.create", "victim.edit", "victim.review", "indicator.search", "indicator.create", "indicator.reveal"],
        "EFM Manager": ["entity.view", "entity.review", "victim.view", "victim.review", "indicator.search"],
        "Read-Only EFM User": ["entity.view"],
    }
    for role_name, codes in grants.items():
        role_id = roles.get(role_name)
        if role_id is None:
            continue
        for code in codes:
            bind.execute(sa.text("""INSERT INTO role_permissions (role_id, permission_id)
                SELECT :role_id, :permission_id WHERE NOT EXISTS (
                    SELECT 1 FROM role_permissions WHERE role_id=:role_id AND permission_id=:permission_id)"""),
                {"role_id": role_id, "permission_id": permission_ids[code]})


def downgrade() -> None:
    raise RuntimeError("Revision 0005 is forward-only; do not downgrade historical intelligence data.")
