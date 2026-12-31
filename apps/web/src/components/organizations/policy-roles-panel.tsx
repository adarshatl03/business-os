"use client";

import { useEffect, useMemo, useState } from "react";

import { Button, Select } from "@/components/ui/form-controls";
import { IdentityApiError } from "@/lib/identity-api";
import {
  assignMemberPolicyRole,
  listMemberPolicyRoles,
  listPolicyRoles,
  revokeMemberPolicyRole,
  type Member,
  type PolicyRole,
} from "@/lib/organization-api";

const ROLE_ACCESS: Record<string, string[]> = {
  owner: [
    "Update organization settings",
    "Manage members and invitations",
    "Assign policy roles",
    "Export tenant metadata",
    "Close the organization",
    "Approve support grants",
  ],
  builder: ["Configure applications", "Publish applications"],
  manager: ["Read assigned records", "Approve workflow tasks"],
  employee: ["Create records", "Read own records", "Update own records"],
  auditor: ["Read permitted records", "Read audit events"],
};

function fieldMessage(error: unknown): string {
  if (error instanceof IdentityApiError) {
    return error.fields[0]?.message ?? error.message;
  }
  return "The request could not be completed.";
}

function effectiveAccess(roles: PolicyRole[]): string[] {
  return [...new Set(roles.flatMap((role) => ROLE_ACCESS[role.key] ?? []))];
}

export function PolicyRolesPanel({
  organizationId,
  members,
  canWrite,
  onStatus,
  onError,
}: {
  organizationId: string;
  members: Member[];
  canWrite: boolean;
  onStatus: (message: string) => void;
  onError: (message: string | null) => void;
}) {
  const [catalog, setCatalog] = useState<PolicyRole[] | null>(null);
  const [assigned, setAssigned] = useState<Record<string, PolicyRole[]>>({});
  const [selectedMemberId, setSelectedMemberId] = useState(members[0]?.id ?? "");
  const [selectedRoleKey, setSelectedRoleKey] = useState("builder");
  const [pending, setPending] = useState<{
    action: "assign" | "revoke";
    roleKey: string;
  } | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const selectedMember = members.find((member) => member.id === selectedMemberId) ?? members[0];
  const selectedRoles = useMemo(
    () => (selectedMember ? (assigned[selectedMember.id] ?? []) : []),
    [assigned, selectedMember],
  );
  const assignedKeys = new Set(selectedRoles.map((role) => role.key));
  const availableRoles = (catalog ?? []).filter((role) => !assignedKeys.has(role.key));
  const summary = useMemo(() => effectiveAccess(selectedRoles), [selectedRoles]);

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      listPolicyRoles(organizationId),
      Promise.all(
        members.map(async (member) => {
          const payload = await listMemberPolicyRoles(organizationId, member.id);
          return [member.id, payload.roles] as const;
        }),
      ),
    ])
      .then(([rolePayload, memberRoles]) => {
        if (cancelled) {
          return;
        }
        setCatalog(rolePayload.roles);
        setAssigned(Object.fromEntries(memberRoles));
        setLoadError(null);
      })
      .catch((caught) => {
        if (!cancelled) {
          setLoadError(fieldMessage(caught));
        }
      });
    return () => {
      cancelled = true;
    };
  }, [organizationId, members]);

  async function applyPending() {
    if (!selectedMember || !pending) {
      return;
    }
    onError(null);
    try {
      const payload =
        pending.action === "assign"
          ? await assignMemberPolicyRole(organizationId, selectedMember.id, pending.roleKey)
          : await revokeMemberPolicyRole(organizationId, selectedMember.id, pending.roleKey);
      setAssigned((current) => ({ ...current, [selectedMember.id]: payload.roles }));
      setPending(null);
      onStatus(
        pending.action === "assign"
          ? `Assigned ${pending.roleKey} to ${selectedMember.email}.`
          : `Removed ${pending.roleKey} from ${selectedMember.email}.`,
      );
    } catch (caught) {
      onError(fieldMessage(caught));
    }
  }

  return (
    <section className="flex flex-col gap-3" aria-labelledby="policy-roles-heading">
      <h2 id="policy-roles-heading" className="text-lg font-medium">
        Policy roles
      </h2>
      <p>
        Seeded roles combine. They are not a privilege ladder, and owner administration does not
        grant production record access by itself.
      </p>
      {loadError ? <p role="alert">{loadError}</p> : null}
      {catalog === null && !loadError ? <p role="status">Loading policy roles…</p> : null}
      {catalog !== null && selectedMember ? (
        <>
          <Select
            id="policy-member"
            label="Member"
            value={selectedMember.id}
            options={members.map((member) => ({ value: member.id, label: member.email }))}
            onChange={(event) => {
              setSelectedMemberId(event.target.value);
              setPending(null);
            }}
          />
          <p>
            Assigned roles for {selectedMember.email}:{" "}
            {selectedRoles.length > 0 ? selectedRoles.map((role) => role.name).join(", ") : "none"}
          </p>
          <div>
            <h3 className="font-medium">Effective access</h3>
            {summary.length > 0 ? (
              <ul className="list-disc pl-5">
                {summary.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            ) : (
              <p>No seeded grants. Access stays denied.</p>
            )}
            <p>Record and field access still depends on later record policies.</p>
          </div>
          {canWrite ? (
            <div className="flex flex-col gap-3">
              <Select
                id="policy-role-key"
                label="Role to assign"
                value={
                  availableRoles.some((role) => role.key === selectedRoleKey)
                    ? selectedRoleKey
                    : (availableRoles[0]?.key ?? "")
                }
                options={availableRoles.map((role) => ({ value: role.key, label: role.name }))}
                disabled={availableRoles.length === 0}
                onChange={(event) => setSelectedRoleKey(event.target.value)}
              />
              <Button
                type="button"
                disabled={availableRoles.length === 0}
                onClick={() =>
                  setPending({
                    action: "assign",
                    roleKey: availableRoles.some((role) => role.key === selectedRoleKey)
                      ? selectedRoleKey
                      : (availableRoles[0]?.key ?? ""),
                  })
                }
              >
                Review role assignment
              </Button>
              <ul className="flex flex-col gap-2">
                {selectedRoles.map((role) => (
                  <li key={role.id}>
                    <Button
                      type="button"
                      onClick={() => setPending({ action: "revoke", roleKey: role.key })}
                    >
                      Review removal of {role.name}
                    </Button>
                  </li>
                ))}
              </ul>
              {pending ? (
                <div className="flex flex-wrap gap-2" role="group" aria-label="Confirm role change">
                  <p>
                    Confirm {pending.action} of {pending.roleKey} for {selectedMember.email}?
                  </p>
                  <Button type="button" onClick={() => void applyPending()}>
                    Confirm role change
                  </Button>
                  <Button type="button" onClick={() => setPending(null)}>
                    Cancel role change
                  </Button>
                </div>
              ) : null}
            </div>
          ) : (
            <p>Role changes are unavailable while this organization is not active.</p>
          )}
        </>
      ) : null}
    </section>
  );
}
