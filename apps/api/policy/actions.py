from __future__ import annotations

# Catalog of protected actions. Unknown actions deny even if a stray policy row exists.
CRUD_ACTIONS = frozenset(
    {
        "record.create",
        "record.read",
        "record.update",
        "record.delete",
    }
)
PUBLISH_ACTIONS = frozenset({"application.configure", "application.publish"})
EXPORT_ACTIONS = frozenset({"organization.export", "record.export", "audit.export"})
ATTACH_ACTIONS = frozenset({"file.attach", "file.download"})
TRANSITION_ACTIONS = frozenset(
    {
        "workflow.submit",
        "workflow.approve",
        "workflow.transition",
    }
)
TASK_ACTIONS = frozenset({"task.complete", "task.reassign"})
SUPPORT_ACTIONS = frozenset({"support.records.read", "support.grant"})
ORGANIZATION_ACTIONS = frozenset(
    {
        "organization.settings.update",
        "organization.members.manage",
        "organization.roles.manage",
        "organization.close",
        "audit.read",
        "support.grant.approve",
    }
)

PROTECTED_ACTIONS = (
    CRUD_ACTIONS
    | PUBLISH_ACTIONS
    | EXPORT_ACTIONS
    | ATTACH_ACTIONS
    | TRANSITION_ACTIONS
    | TASK_ACTIONS
    | SUPPORT_ACTIONS
    | ORGANIZATION_ACTIONS
)

# Existing tenant lifecycle checks keep their short names; grants use policy actions.
LIFECYCLE_POLICY_ACTIONS = {
    "invite": "organization.members.manage",
    "settings": "organization.settings.update",
    "members": "organization.members.manage",
    "transfer": "organization.roles.manage",
    "close": "organization.close",
    "export": "organization.export",
    "request_deletion": "organization.close",
    "reopen": "organization.close",
}
