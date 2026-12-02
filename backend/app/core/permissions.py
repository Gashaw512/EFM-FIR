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
ENTITY_VIEW = "entity.view"
ENTITY_SENSITIVE_VIEW = "entity.sensitive.view"
ENTITY_CREATE = "entity.create"
ENTITY_EDIT = "entity.edit"
ENTITY_REVIEW = "entity.review"
VICTIM_VIEW = "victim.view"
VICTIM_SENSITIVE_VIEW = "victim.sensitive.view"
VICTIM_SEARCH = "victim.search"
VICTIM_CREATE = "victim.create"
VICTIM_EDIT = "victim.edit"
VICTIM_REVIEW = "victim.review"
INDICATOR_SEARCH = "indicator.search"
INDICATOR_CREATE = "indicator.create"
INDICATOR_REVEAL = "indicator.reveal"
SYSTEM_HEALTH_MANAGE = "system.health.manage"
INCIDENT_EVIDENCE_VIEW = "incident.evidence.view"
INCIDENT_EVIDENCE_UPLOAD = "incident.evidence.upload"
DEPARTMENT_MANAGE = "department.manage"
DEPARTMENT_MEMBERSHIP_MANAGE = "department.membership.manage"
COORDINATION_VIEW = "coordination.request.view"
COORDINATION_VIEW_ALL = "coordination.request.view_all"
COORDINATION_CREATE = "coordination.request.create"
COORDINATION_ASSIGN = "coordination.request.assign"
COORDINATION_RESPOND = "coordination.request.respond"
COORDINATION_REVIEW = "coordination.request.review"
COORDINATION_CLOSE = "coordination.request.close"

EFM_USER = "EFM"
DEPARTMENT_USER = "DEPARTMENT"
USER_CATEGORIES = {EFM_USER, DEPARTMENT_USER}

# Department identities can see/respond to requests within their current
# membership scope. This allowlist is also applied while resolving permissions
# so a bad role-permission row cannot expose EFM incident APIs.
DEPARTMENT_ALLOWED_PERMISSIONS = {COORDINATION_VIEW, COORDINATION_RESPOND}

# These permissions stay confined to the protected system administrator
# template. Custom roles cannot delegate system-wide administration or
# sensitive oversight through the role editor.
PROTECTED_ADMIN_PERMISSIONS = {
    INCIDENT_OVERSIGHT_VIEW, USER_MANAGE, REFERENCE_MANAGE, AUDIT_VIEW,
    SYSTEM_HEALTH_MANAGE, DEPARTMENT_MANAGE, DEPARTMENT_MEMBERSHIP_MANAGE,
}
PROTECTED_SENSITIVE_PERMISSIONS = {
    ENTITY_SENSITIVE_VIEW, VICTIM_SENSITIVE_VIEW, VICTIM_SEARCH, INDICATOR_REVEAL,
    INDICATOR_SEARCH, EXPORT_RECORDS, INCIDENT_EVIDENCE_VIEW, INCIDENT_EVIDENCE_UPLOAD,
}

PERMISSIONS: dict[str, str] = {
    INCIDENT_VIEW: "View incidents and the incident dashboard",
    INCIDENT_OVERSIGHT_VIEW: "View redacted incident and dashboard oversight summaries",
    INCIDENT_CREATE: "Register new incidents",
    INCIDENT_EDIT: "Edit incident information",
    INCIDENT_REVIEW: "Review incidents and update review/investigation status",
    USER_MANAGE: "Create, edit, activate and deactivate users and assign roles",
    REFERENCE_MANAGE: "Manage Fraud Categories, Fraud Types, sources, statuses and other reference data",
    REPORT_VIEW: "View reports and analytics",
    EXPORT_RECORDS: "Export records to Excel or PDF",
    AUDIT_VIEW: "View the audit trail",
    ENTITY_VIEW: "View masked entity profiles and incident associations",
    ENTITY_SENSITIVE_VIEW: "View decrypted entity profile identifiers",
    ENTITY_CREATE: "Create entity profiles and incident associations",
    ENTITY_EDIT: "Edit entity profiles and associations",
    ENTITY_REVIEW: "Review entity association status and supporting evidence",
    VICTIM_VIEW: "View masked victim profiles and incident relationships",
    VICTIM_SENSITIVE_VIEW: "View decrypted victim personal information",
    VICTIM_SEARCH: "Search victims using protected exact-match identifiers",
    VICTIM_CREATE: "Create victim profiles and incident associations",
    VICTIM_EDIT: "Edit victim profiles and associations",
    VICTIM_REVIEW: "Review victim claim and notification status",
    INDICATOR_SEARCH: "Search historical indicators using protected exact matches",
    INDICATOR_CREATE: "Register and associate historical indicators",
    INDICATOR_REVEAL: "View complete historical indicator values",
    SYSTEM_HEALTH_MANAGE: "Run and review server and application diagnostics",
    INCIDENT_EVIDENCE_VIEW: "View metadata and download clean evidence for authorized incidents",
    INCIDENT_EVIDENCE_UPLOAD: "Upload and rescan evidence for authorized incidents",
    DEPARTMENT_MANAGE: "Create, update, and deactivate organizational departments",
    DEPARTMENT_MEMBERSHIP_MANAGE: "Manage effective-dated department membership",
    COORDINATION_VIEW: "View coordination requests created by or assigned to the user",
    COORDINATION_VIEW_ALL: "View coordination requests across the EFM function",
    COORDINATION_CREATE: "Create incident-linked departmental coordination requests",
    COORDINATION_ASSIGN: "Assign and reassign requests to departments and members",
    COORDINATION_RESPOND: "Submit departmental responses to assigned requests",
    COORDINATION_REVIEW: "Review responses and request clarification",
    COORDINATION_CLOSE: "Close or reopen a reviewed coordination request",
}

SYSTEM_ADMINISTRATOR = "System Administrator"
EFM_MANAGER = "EFM Manager"
EFM_SUPERVISOR = "EFM Supervisor"
EFM_OFFICER = "EFM Officer"
READ_ONLY = "Read-Only EFM User"
DEPARTMENT_REQUEST_PARTICIPANT = "Department Request Participant"

ROLE_PERMISSIONS: dict[str, list[str]] = {
    SYSTEM_ADMINISTRATOR: [INCIDENT_OVERSIGHT_VIEW, USER_MANAGE, REFERENCE_MANAGE, AUDIT_VIEW, SYSTEM_HEALTH_MANAGE,
                           DEPARTMENT_MANAGE, DEPARTMENT_MEMBERSHIP_MANAGE],
    EFM_MANAGER: [INCIDENT_VIEW, INCIDENT_REVIEW, REPORT_VIEW, EXPORT_RECORDS, ENTITY_VIEW, ENTITY_REVIEW, VICTIM_VIEW, VICTIM_REVIEW, INDICATOR_SEARCH, INCIDENT_EVIDENCE_VIEW,
                  COORDINATION_VIEW, COORDINATION_VIEW_ALL, COORDINATION_ASSIGN, COORDINATION_REVIEW, COORDINATION_CLOSE],
    EFM_SUPERVISOR: [INCIDENT_VIEW, INCIDENT_EDIT, INCIDENT_REVIEW, REPORT_VIEW, ENTITY_VIEW, ENTITY_SENSITIVE_VIEW, ENTITY_CREATE, ENTITY_EDIT, ENTITY_REVIEW, VICTIM_VIEW, VICTIM_SENSITIVE_VIEW, VICTIM_SEARCH, VICTIM_CREATE, VICTIM_EDIT, VICTIM_REVIEW, INDICATOR_SEARCH, INDICATOR_CREATE, INDICATOR_REVEAL, INCIDENT_EVIDENCE_VIEW, INCIDENT_EVIDENCE_UPLOAD,
                     COORDINATION_VIEW, COORDINATION_VIEW_ALL, COORDINATION_CREATE, COORDINATION_ASSIGN, COORDINATION_RESPOND, COORDINATION_REVIEW, COORDINATION_CLOSE],
    EFM_OFFICER: [INCIDENT_VIEW, INCIDENT_CREATE, INCIDENT_EDIT, ENTITY_VIEW, ENTITY_SENSITIVE_VIEW, ENTITY_CREATE, ENTITY_EDIT, VICTIM_SEARCH, VICTIM_CREATE, INDICATOR_SEARCH, INDICATOR_CREATE, INCIDENT_EVIDENCE_VIEW, INCIDENT_EVIDENCE_UPLOAD,
                  COORDINATION_VIEW, COORDINATION_CREATE, COORDINATION_RESPOND],
    READ_ONLY: [INCIDENT_VIEW, REPORT_VIEW, ENTITY_VIEW],
    DEPARTMENT_REQUEST_PARTICIPANT: [COORDINATION_VIEW, COORDINATION_RESPOND],
}

ROLE_CATEGORIES: dict[str, str] = {**{name: EFM_USER for name in ROLE_PERMISSIONS},
                                   DEPARTMENT_REQUEST_PARTICIPANT: DEPARTMENT_USER}

ROLE_DESCRIPTIONS: dict[str, str] = {
    SYSTEM_ADMINISTRATOR: "Manage application access and approved system configuration.",
    EFM_MANAGER: "Review fraud incidents, reports, and departmental coordination.",
    EFM_SUPERVISOR: "Supervise incident registration, investigation, and coordination.",
    EFM_OFFICER: "Register and maintain fraud incidents and related information.",
    READ_ONLY: "Read authorized incident and entity information.",
    DEPARTMENT_REQUEST_PARTICIPANT: "View and respond to requests within an active department membership.",
}
