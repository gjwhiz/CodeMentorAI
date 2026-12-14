"""Runtime privileges shared by role provisioning and readiness checks."""

RUNTIME_TABLE_PRIVILEGES = {
    "users": ("SELECT", "INSERT", "UPDATE"),
    "refresh_sessions": ("SELECT", "INSERT", "UPDATE"),
    "refresh_tokens": ("SELECT", "INSERT", "UPDATE"),
    "auth_login_limits": ("SELECT", "INSERT", "UPDATE"),
    "classrooms": ("SELECT", "INSERT", "UPDATE"),
    "classroom_memberships": ("SELECT", "INSERT", "UPDATE"),
    "classroom_join_codes": ("SELECT", "INSERT", "UPDATE"),
    "auth_audit_events": ("INSERT",),
    "assignments": ("SELECT", "INSERT", "UPDATE"),
    "assignment_versions": ("SELECT", "INSERT", "UPDATE"),
    "assignment_test_cases": ("SELECT", "INSERT", "UPDATE", "DELETE"),
    "reference_solutions": ("SELECT", "INSERT", "UPDATE", "DELETE"),
    "concept_tags": ("SELECT", "INSERT"),
    "assignment_concepts": ("SELECT", "INSERT", "DELETE"),
}
