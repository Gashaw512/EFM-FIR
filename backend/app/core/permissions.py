"""Permission catalog and role matrix. The database is synced from this by app.services.rbac."""

INCIDENT_VIEW = "incident.view"
INCIDENT_OVERSIGHT_VIEW = "incident.oversight.view"
INCIDENT_CREATE = "incident.create"
INCIDENT_EDIT = "incident.edit"
INCIDENT_REVIEW = "incident.review"
USER_MANAGE = "user.manage"
REFERENCE_MANAGE = "reference.manage"
REPORT_VIEW = "report.view"
EXPORT_RECORDS = "export.records"
AUDIT_VIEW = "audit.view"

PERMISSIONS: dict[str, str] = {
    INCIDENT_VIEW: "View incidents and the incident dashboard",
    INCIDENT_OVERSIGHT_VIEW: "View redacted incident and dashboard oversight summaries",
    INCIDENT_CREATE: "Register new incidents",
    INCIDENT_EDIT: "Edit incident information",
    INCIDENT_REVIEW: "Review incidents and update review/investigation status",
    USER_MANAGE: "Create, edit, activate and deactivate users and assign roles",
    REFERENCE_MANAGE: "Manage fraud types, sources, statuses and other reference data",
    REPORT_VIEW: "View reports and analytics",
    EXPORT_RECORDS: "Export records to Excel or PDF",
    AUDIT_VIEW: "View the audit trail",
}

SYSTEM_ADMINISTRATOR = "System Administrator"
EFM_MANAGER = "EFM Manager"
EFM_SUPERVISOR = "EFM Supervisor"
EFM_OFFICER = "EFM Officer"
READ_ONLY = "Read-Only EFM User"

ROLE_PERMISSIONS: dict[str, list[str]] = {
    SYSTEM_ADMINISTRATOR: [INCIDENT_OVERSIGHT_VIEW, USER_MANAGE, REFERENCE_MANAGE, AUDIT_VIEW],
    EFM_MANAGER: [INCIDENT_VIEW, INCIDENT_REVIEW, REPORT_VIEW, EXPORT_RECORDS],
    EFM_SUPERVISOR: [INCIDENT_VIEW, INCIDENT_EDIT, INCIDENT_REVIEW, REPORT_VIEW],
    EFM_OFFICER: [INCIDENT_VIEW, INCIDENT_CREATE, INCIDENT_EDIT],
    READ_ONLY: [INCIDENT_VIEW, REPORT_VIEW],
}
