"""Frozen initial PostgreSQL schema from the original revision 0001.

This revision intentionally contains fixed DDL and never imports live application models.
Do not edit after release; add schema changes in new Alembic revisions.
"""
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


SCHEMA_SQL = r"""
CREATE TABLE roles (
	name VARCHAR(64) NOT NULL,
	description VARCHAR(255),
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_roles PRIMARY KEY (id),
	CONSTRAINT uq_roles_name UNIQUE (name)
);

CREATE TABLE permissions (
	code VARCHAR(100) NOT NULL,
	description VARCHAR(255),
	id UUID NOT NULL,
	CONSTRAINT pk_permissions PRIMARY KEY (id),
	CONSTRAINT uq_permissions_code UNIQUE (code)
);

CREATE TABLE app_users (
	username VARCHAR(100) NOT NULL,
	full_name VARCHAR(200) NOT NULL,
	email VARCHAR(255),
	password_hash VARCHAR(255),
	is_active BOOLEAN NOT NULL,
	last_login_at TIMESTAMP WITH TIME ZONE,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_app_users PRIMARY KEY (id),
	CONSTRAINT uq_app_users_username UNIQUE (username),
	CONSTRAINT uq_app_users_email UNIQUE (email)
);

CREATE TABLE revoked_tokens (
	jti VARCHAR(64) NOT NULL,
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
	CONSTRAINT pk_revoked_tokens PRIMARY KEY (jti)
);

CREATE INDEX ix_revoked_tokens_expires_at ON revoked_tokens (expires_at);

CREATE TABLE fraud_types (
	name VARCHAR(150) NOT NULL,
	is_active BOOLEAN NOT NULL,
	sort_order INTEGER NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_fraud_types PRIMARY KEY (id),
	CONSTRAINT uq_fraud_types_name UNIQUE (name)
);

CREATE TABLE incident_sources (
	name VARCHAR(150) NOT NULL,
	is_active BOOLEAN NOT NULL,
	sort_order INTEGER NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_incident_sources PRIMARY KEY (id),
	CONSTRAINT uq_incident_sources_name UNIQUE (name)
);

CREATE TABLE incident_statuses (
	name VARCHAR(100) NOT NULL,
	is_terminal BOOLEAN NOT NULL,
	is_active BOOLEAN NOT NULL,
	sort_order INTEGER NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_incident_statuses PRIMARY KEY (id),
	CONSTRAINT uq_incident_statuses_name UNIQUE (name)
);

CREATE TABLE branches (
	code VARCHAR(50),
	name VARCHAR(200) NOT NULL,
	is_active BOOLEAN NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_branches PRIMARY KEY (id),
	CONSTRAINT uq_branches_code UNIQUE (code)
);

CREATE TABLE system_settings (
	key VARCHAR(100) NOT NULL,
	value TEXT NOT NULL,
	description VARCHAR(255),
	CONSTRAINT pk_system_settings PRIMARY KEY (key)
);

CREATE TABLE role_permissions (
	role_id UUID NOT NULL,
	permission_id UUID NOT NULL,
	CONSTRAINT pk_role_permissions PRIMARY KEY (role_id, permission_id),
	CONSTRAINT fk_role_permissions_role_id_roles FOREIGN KEY(role_id) REFERENCES roles (id) ON DELETE CASCADE,
	CONSTRAINT fk_role_permissions_permission_id_permissions FOREIGN KEY(permission_id) REFERENCES permissions (id) ON DELETE CASCADE
);

CREATE TABLE user_roles (
	user_id UUID NOT NULL,
	role_id UUID NOT NULL,
	CONSTRAINT pk_user_roles PRIMARY KEY (user_id, role_id),
	CONSTRAINT uq_user_roles_user_role UNIQUE (user_id, role_id),
	CONSTRAINT fk_user_roles_user_id_app_users FOREIGN KEY(user_id) REFERENCES app_users (id) ON DELETE CASCADE,
	CONSTRAINT fk_user_roles_role_id_roles FOREIGN KEY(role_id) REFERENCES roles (id) ON DELETE CASCADE
);

CREATE TABLE audit_logs (
	occurred_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	user_id UUID,
	action VARCHAR(100) NOT NULL,
	record_type VARCHAR(100) NOT NULL,
	record_ref VARCHAR(100),
	previous_value JSONB,
	new_value JSONB,
	details TEXT,
	id UUID NOT NULL,
	CONSTRAINT pk_audit_logs PRIMARY KEY (id),
	CONSTRAINT fk_audit_logs_user_id_app_users FOREIGN KEY(user_id) REFERENCES app_users (id)
);

CREATE INDEX ix_audit_logs_user_id ON audit_logs (user_id);

CREATE INDEX ix_audit_logs_occurred_at ON audit_logs (occurred_at);

CREATE INDEX ix_audit_logs_record_ref ON audit_logs (record_ref);

CREATE TABLE entities (
	entity_ref VARCHAR(40) NOT NULL,
	entity_type VARCHAR(20) NOT NULL,
	full_name VARCHAR(255),
	alias VARCHAR(255),
	address VARCHAR(500),
	country_region VARCHAR(100),
	first_observed_date DATE,
	last_observed_date DATE,
	association_status VARCHAR(20) NOT NULL,
	internal_notes TEXT,
	created_by_id UUID NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_entities PRIMARY KEY (id),
	CONSTRAINT uq_entities_entity_ref UNIQUE (entity_ref),
	CONSTRAINT fk_entities_created_by_id_app_users FOREIGN KEY(created_by_id) REFERENCES app_users (id)
);

CREATE INDEX ix_entities_association_status ON entities (association_status);

CREATE TABLE victims (
	victim_ref VARCHAR(40) NOT NULL,
	customer_reference VARCHAR(100),
	full_name_encrypted BYTEA,
	account_reference_encrypted BYTEA,
	account_reference_hmac VARCHAR(64),
	phone_encrypted BYTEA,
	phone_hmac VARCHAR(64),
	branch_id UUID,
	customer_segment VARCHAR(100),
	notification_status VARCHAR(50),
	claim_status VARCHAR(50),
	supporting_document_reference VARCHAR(200),
	internal_notes TEXT,
	created_by_id UUID NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_victims PRIMARY KEY (id),
	CONSTRAINT uq_victims_victim_ref UNIQUE (victim_ref),
	CONSTRAINT fk_victims_branch_id_branches FOREIGN KEY(branch_id) REFERENCES branches (id),
	CONSTRAINT fk_victims_created_by_id_app_users FOREIGN KEY(created_by_id) REFERENCES app_users (id)
);

CREATE INDEX ix_victims_customer_reference ON victims (customer_reference);

CREATE INDEX ix_victims_account_reference_hmac ON victims (account_reference_hmac);

CREATE INDEX ix_victims_phone_hmac ON victims (phone_hmac);

CREATE TABLE fraud_subtypes (
	fraud_type_id UUID NOT NULL,
	name VARCHAR(150) NOT NULL,
	is_active BOOLEAN NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_fraud_subtypes PRIMARY KEY (id),
	CONSTRAINT uq_fraud_subtypes_type_name UNIQUE (fraud_type_id, name),
	CONSTRAINT fk_fraud_subtypes_fraud_type_id_fraud_types FOREIGN KEY(fraud_type_id) REFERENCES fraud_types (id) ON DELETE RESTRICT
);

CREATE INDEX ix_fraud_subtypes_fraud_type_id ON fraud_subtypes (fraud_type_id);

CREATE TABLE incidents (
	incident_ref VARCHAR(60) NOT NULL,
	external_reference VARCHAR(100),
	incident_date DATE NOT NULL,
	date_detected DATE,
	date_reported DATE,
	fraud_type_id UUID NOT NULL,
	fraud_subtype_id UUID,
	source_id UUID,
	status_id UUID NOT NULL,
	branch_id UUID,
	reporting_department VARCHAR(150),
	reporting_officer VARCHAR(150),
	brief_description VARCHAR(500) NOT NULL,
	detailed_description TEXT,
	detection_method VARCHAR(200),
	fraud_channel VARCHAR(100),
	incident_location VARCHAR(200),
	transaction_reference VARCHAR(100),
	investigation_status VARCHAR(100),
	is_confirmed_fraud BOOLEAN DEFAULT 'false' NOT NULL,
	assigned_officer_id UUID,
	registered_by_id UUID NOT NULL,
	last_updated_by_id UUID,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_incidents PRIMARY KEY (id),
	CONSTRAINT uq_incidents_incident_ref UNIQUE (incident_ref),
	CONSTRAINT fk_incidents_fraud_type_id_fraud_types FOREIGN KEY(fraud_type_id) REFERENCES fraud_types (id),
	CONSTRAINT fk_incidents_fraud_subtype_id_fraud_subtypes FOREIGN KEY(fraud_subtype_id) REFERENCES fraud_subtypes (id),
	CONSTRAINT fk_incidents_source_id_incident_sources FOREIGN KEY(source_id) REFERENCES incident_sources (id),
	CONSTRAINT fk_incidents_status_id_incident_statuses FOREIGN KEY(status_id) REFERENCES incident_statuses (id),
	CONSTRAINT fk_incidents_branch_id_branches FOREIGN KEY(branch_id) REFERENCES branches (id),
	CONSTRAINT fk_incidents_assigned_officer_id_app_users FOREIGN KEY(assigned_officer_id) REFERENCES app_users (id),
	CONSTRAINT fk_incidents_registered_by_id_app_users FOREIGN KEY(registered_by_id) REFERENCES app_users (id),
	CONSTRAINT fk_incidents_last_updated_by_id_app_users FOREIGN KEY(last_updated_by_id) REFERENCES app_users (id)
);

CREATE INDEX ix_incidents_status_id ON incidents (status_id);

CREATE INDEX ix_incidents_branch_id ON incidents (branch_id);

CREATE INDEX ix_incidents_is_confirmed_fraud ON incidents (is_confirmed_fraud);

CREATE INDEX ix_incidents_incident_date ON incidents (incident_date);

CREATE INDEX ix_incidents_assigned_officer_id ON incidents (assigned_officer_id);

CREATE INDEX ix_incidents_fraud_type_id ON incidents (fraud_type_id);

CREATE TABLE entity_identifiers (
	entity_id UUID NOT NULL,
	identifier_type VARCHAR(30) NOT NULL,
	value_encrypted BYTEA NOT NULL,
	lookup_hmac VARCHAR(64) NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	id UUID NOT NULL,
	CONSTRAINT pk_entity_identifiers PRIMARY KEY (id),
	CONSTRAINT uq_entity_identifier UNIQUE (entity_id, identifier_type, lookup_hmac),
	CONSTRAINT fk_entity_identifiers_entity_id_entities FOREIGN KEY(entity_id) REFERENCES entities (id) ON DELETE CASCADE
);

CREATE INDEX ix_entity_identifiers_entity_id ON entity_identifiers (entity_id);

CREATE INDEX ix_entity_identifiers_lookup_hmac ON entity_identifiers (lookup_hmac);

CREATE TABLE financial_impacts (
	incident_id UUID NOT NULL,
	currency VARCHAR(3) NOT NULL,
	attempted_amount NUMERIC(18, 2) NOT NULL,
	successful_amount NUMERIC(18, 2) NOT NULL,
	total_exposure NUMERIC(18, 2) NOT NULL,
	actual_loss NUMERIC(18, 2) NOT NULL,
	recovered_amount NUMERIC(18, 2) NOT NULL,
	adjustment_note TEXT,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_financial_impacts PRIMARY KEY (id),
	CONSTRAINT uq_financial_impacts_incident_id UNIQUE (incident_id),
	CONSTRAINT ck_financial_impacts_attempted_nonneg CHECK (attempted_amount >= 0),
	CONSTRAINT ck_financial_impacts_successful_nonneg CHECK (successful_amount >= 0),
	CONSTRAINT ck_financial_impacts_exposure_nonneg CHECK (total_exposure >= 0),
	CONSTRAINT ck_financial_impacts_loss_nonneg CHECK (actual_loss >= 0),
	CONSTRAINT ck_financial_impacts_recovered_nonneg CHECK (recovered_amount >= 0),
	CONSTRAINT ck_financial_impacts_recovery_within_loss CHECK (recovered_amount <= actual_loss OR adjustment_note IS NOT NULL),
	CONSTRAINT fk_financial_impacts_incident_id_incidents FOREIGN KEY(incident_id) REFERENCES incidents (id) ON DELETE CASCADE
);

CREATE TABLE incident_status_history (
	incident_id UUID NOT NULL,
	from_status_id UUID,
	to_status_id UUID NOT NULL,
	changed_by_id UUID NOT NULL,
	changed_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	reason TEXT,
	id UUID NOT NULL,
	CONSTRAINT pk_incident_status_history PRIMARY KEY (id),
	CONSTRAINT fk_incident_status_history_incident_id_incidents FOREIGN KEY(incident_id) REFERENCES incidents (id) ON DELETE CASCADE,
	CONSTRAINT fk_incident_status_history_from_status_id_incident_statuses FOREIGN KEY(from_status_id) REFERENCES incident_statuses (id),
	CONSTRAINT fk_incident_status_history_to_status_id_incident_statuses FOREIGN KEY(to_status_id) REFERENCES incident_statuses (id),
	CONSTRAINT fk_incident_status_history_changed_by_id_app_users FOREIGN KEY(changed_by_id) REFERENCES app_users (id)
);

CREATE INDEX ix_incident_status_history_incident_id ON incident_status_history (incident_id);

CREATE TABLE related_incidents (
	incident_id UUID NOT NULL,
	related_incident_id UUID NOT NULL,
	relationship_type VARCHAR(50) NOT NULL,
	notes TEXT,
	created_by_id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	id UUID NOT NULL,
	CONSTRAINT pk_related_incidents PRIMARY KEY (id),
	CONSTRAINT uq_related_incidents_pair UNIQUE (incident_id, related_incident_id, relationship_type),
	CONSTRAINT ck_related_incidents_no_self_link CHECK (incident_id <> related_incident_id),
	CONSTRAINT fk_related_incidents_incident_id_incidents FOREIGN KEY(incident_id) REFERENCES incidents (id) ON DELETE CASCADE,
	CONSTRAINT fk_related_incidents_related_incident_id_incidents FOREIGN KEY(related_incident_id) REFERENCES incidents (id) ON DELETE CASCADE,
	CONSTRAINT fk_related_incidents_created_by_id_app_users FOREIGN KEY(created_by_id) REFERENCES app_users (id)
);

CREATE INDEX ix_related_incidents_incident_id ON related_incidents (incident_id);

CREATE INDEX ix_related_incidents_related_incident_id ON related_incidents (related_incident_id);

CREATE TABLE investigation_notes (
	incident_id UUID NOT NULL,
	note_type VARCHAR(50) NOT NULL,
	body TEXT NOT NULL,
	follow_up_date DATE,
	created_by_id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	id UUID NOT NULL,
	CONSTRAINT pk_investigation_notes PRIMARY KEY (id),
	CONSTRAINT fk_investigation_notes_incident_id_incidents FOREIGN KEY(incident_id) REFERENCES incidents (id) ON DELETE CASCADE,
	CONSTRAINT fk_investigation_notes_created_by_id_app_users FOREIGN KEY(created_by_id) REFERENCES app_users (id)
);

CREATE INDEX ix_investigation_notes_incident_id ON investigation_notes (incident_id);

CREATE TABLE evidence_metadata (
	incident_id UUID NOT NULL,
	original_filename VARCHAR(255) NOT NULL,
	storage_key VARCHAR(500) NOT NULL,
	content_type VARCHAR(100),
	sha256 VARCHAR(64),
	uploaded_by_id UUID NOT NULL,
	uploaded_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	id UUID NOT NULL,
	CONSTRAINT pk_evidence_metadata PRIMARY KEY (id),
	CONSTRAINT fk_evidence_metadata_incident_id_incidents FOREIGN KEY(incident_id) REFERENCES incidents (id) ON DELETE CASCADE,
	CONSTRAINT fk_evidence_metadata_uploaded_by_id_app_users FOREIGN KEY(uploaded_by_id) REFERENCES app_users (id)
);

CREATE INDEX ix_evidence_metadata_incident_id ON evidence_metadata (incident_id);

CREATE TABLE incident_entities (
	incident_id UUID NOT NULL,
	entity_id UUID NOT NULL,
	role VARCHAR(100),
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_incident_entities PRIMARY KEY (incident_id, entity_id),
	CONSTRAINT fk_incident_entities_incident_id_incidents FOREIGN KEY(incident_id) REFERENCES incidents (id) ON DELETE CASCADE,
	CONSTRAINT fk_incident_entities_entity_id_entities FOREIGN KEY(entity_id) REFERENCES entities (id) ON DELETE CASCADE
);

CREATE INDEX ix_incident_entities_entity_id ON incident_entities (entity_id);

CREATE TABLE incident_victims (
	incident_id UUID NOT NULL,
	victim_id UUID NOT NULL,
	reported_exposure NUMERIC(18, 2),
	actual_loss NUMERIC(18, 2),
	recovered_amount NUMERIC(18, 2),
	CONSTRAINT pk_incident_victims PRIMARY KEY (incident_id, victim_id),
	CONSTRAINT fk_incident_victims_incident_id_incidents FOREIGN KEY(incident_id) REFERENCES incidents (id) ON DELETE CASCADE,
	CONSTRAINT fk_incident_victims_victim_id_victims FOREIGN KEY(victim_id) REFERENCES victims (id) ON DELETE CASCADE
);

CREATE INDEX ix_incident_victims_victim_id ON incident_victims (victim_id);
"""


def upgrade() -> None:
    for statement in SCHEMA_SQL.split(";"):
        if statement.strip():
            op.execute(statement)


def downgrade() -> None:
    raise RuntimeError("Revision 0001 is a forward-only baseline; restore from backup instead of downgrading.")
