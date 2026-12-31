from __future__ import annotations

from typing import TypedDict


class SeededRole(TypedDict):
    key: str
    name: str


class SeededPolicy(TypedDict):
    role_key: str
    scope_type: str
    action: str
    effect: str
    predicate: dict[str, str]


SYSTEM_ROLES: tuple[SeededRole, ...] = (
    {"key": "owner", "name": "Owner"},
    {"key": "builder", "name": "Builder"},
    {"key": "manager", "name": "Manager"},
    {"key": "employee", "name": "Employee"},
    {"key": "auditor", "name": "Auditor"},
)

# Default grants stay deny-by-omission. Owner administration does not imply record access.
DEFAULT_POLICIES: tuple[SeededPolicy, ...] = (
    {
        "role_key": "owner",
        "scope_type": "organization",
        "action": "organization.settings.update",
        "effect": "allow",
        "predicate": {},
    },
    {
        "role_key": "owner",
        "scope_type": "organization",
        "action": "organization.members.manage",
        "effect": "allow",
        "predicate": {},
    },
    {
        "role_key": "owner",
        "scope_type": "organization",
        "action": "organization.roles.manage",
        "effect": "allow",
        "predicate": {},
    },
    {
        "role_key": "owner",
        "scope_type": "organization",
        "action": "organization.export",
        "effect": "allow",
        "predicate": {},
    },
    {
        "role_key": "owner",
        "scope_type": "organization",
        "action": "organization.close",
        "effect": "allow",
        "predicate": {},
    },
    {
        "role_key": "owner",
        "scope_type": "organization",
        "action": "support.grant.approve",
        "effect": "allow",
        "predicate": {},
    },
    {
        "role_key": "builder",
        "scope_type": "organization",
        "action": "application.configure",
        "effect": "allow",
        "predicate": {},
    },
    {
        "role_key": "builder",
        "scope_type": "organization",
        "action": "application.publish",
        "effect": "allow",
        "predicate": {},
    },
    {
        "role_key": "manager",
        "scope_type": "organization",
        "action": "record.read",
        "effect": "allow",
        "predicate": {"record_scope": "assigned"},
    },
    {
        "role_key": "manager",
        "scope_type": "organization",
        "action": "workflow.approve",
        "effect": "allow",
        "predicate": {},
    },
    {
        "role_key": "employee",
        "scope_type": "organization",
        "action": "record.create",
        "effect": "allow",
        "predicate": {},
    },
    {
        "role_key": "employee",
        "scope_type": "organization",
        "action": "record.read",
        "effect": "allow",
        "predicate": {"record_scope": "own"},
    },
    {
        "role_key": "employee",
        "scope_type": "organization",
        "action": "record.update",
        "effect": "allow",
        "predicate": {"record_scope": "own"},
    },
    {
        "role_key": "auditor",
        "scope_type": "organization",
        "action": "record.read",
        "effect": "allow",
        "predicate": {"record_scope": "all"},
    },
    {
        "role_key": "auditor",
        "scope_type": "organization",
        "action": "audit.read",
        "effect": "allow",
        "predicate": {},
    },
)
