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
    "submissions": ("SELECT", "INSERT", "UPDATE"),
    "grading_jobs": ("SELECT", "INSERT", "UPDATE"),
    "submission_diagnoses": ("SELECT", "INSERT", "UPDATE"),
    "submission_test_results": ("SELECT", "INSERT"),
    "concept_tags": ("SELECT", "INSERT"),
    "assignment_concepts": ("SELECT", "INSERT", "DELETE"),
}
