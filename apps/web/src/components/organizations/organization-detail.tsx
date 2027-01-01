"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { FormAlert, FormStatus } from "@/components/identity/identity-shell";
import { PolicyRolesPanel } from "@/components/organizations/policy-roles-panel";
import { Button, Select, TextField } from "@/components/ui/form-controls";
import { IdentityApiError, type SessionUser } from "@/lib/identity-api";
import {
  assignMemberRole,
  closeOrganization,
  exportOrganization,
  getOrganization,
  inviteMember,
  listInvitations,
  listMembers,
  reopenOrganization,
  requestOrganizationDeletion,
  revokeInvitation,
  revokeMember,
  switchOrganization,
  transferOwner,
  updateOrganization,
  type Invitation,
  type Member,
  type Organization,
} from "@/lib/organization-api";

const settingsSchema = z.object({
  name: z.string().min(1, "Enter an organization name."),
  timezone: z.string().min(1, "Enter a timezone."),
});

const inviteSchema = z.object({
  email: z.email("Enter a valid email address."),
  role: z.enum(["owner", "member"]),
});

const transferSchema = z.object({
  membershipId: z.string().min(1, "Choose a member."),
  password: z.string().min(1, "Enter your password."),
  totpCode: z.string().optional(),
});

const lifecycleSchema = z.object({
  password: z.string().min(1, "Enter your password."),
  totpCode: z.string().optional(),
});

function fieldMessage(error: unknown): string {
  if (error instanceof IdentityApiError) {
    return error.fields[0]?.message ?? error.message;
  }
  return "The request could not be completed.";
}

export function OrganizationDetail({
  organizationId,
  sessionUser,
}: {
  organizationId: string;
  sessionUser: SessionUser;
}) {
  const [organization, setOrganization] = useState<Organization | null>(null);
  const [members, setMembers] = useState<Member[] | null>(null);
  const [invitations, setInvitations] = useState<Invitation[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState<string | null>(null);
  const settingsForm = useForm<z.infer<typeof settingsSchema>>({
    resolver: zodResolver(settingsSchema),
    defaultValues: { name: "", timezone: "UTC" },
  });
  const inviteForm = useForm<z.infer<typeof inviteSchema>>({
    resolver: zodResolver(inviteSchema),
    defaultValues: { email: "", role: "member" },
  });
  const transferForm = useForm<z.infer<typeof transferSchema>>({
    resolver: zodResolver(transferSchema),
    defaultValues: { membershipId: "", password: "", totpCode: "" },
  });
  const lifecycleForm = useForm<z.infer<typeof lifecycleSchema>>({
    resolver: zodResolver(lifecycleSchema),
    defaultValues: { password: "", totpCode: "" },
  });
  const exportForm = useForm<z.infer<typeof lifecycleSchema>>({
    resolver: zodResolver(lifecycleSchema),
    defaultValues: { password: "", totpCode: "" },
  });
  const deletionForm = useForm<z.infer<typeof lifecycleSchema>>({
    resolver: zodResolver(lifecycleSchema),
    defaultValues: { password: "", totpCode: "" },
  });
  const actorMembership = members?.find((member) => member.email === sessionUser.email);
  const isOwner = actorMembership?.role === "owner";
  const canWrite = organization?.status === "active";
  const transferCandidates =
    members?.filter((member) => member.role === "member" && member.email !== sessionUser.email) ??
    [];
  const ownerCount = members?.filter((member) => member.role === "owner").length ?? 0;

  async function refresh() {
    await switchOrganization(organizationId);
    const [detail, memberList] = await Promise.all([
      getOrganization(organizationId),
      listMembers(organizationId),
    ]);
    setOrganization(detail.organization);
    setMembers(memberList.members);
    settingsForm.reset({
      name: detail.organization.name,
      timezone: detail.organization.timezone,
    });
    const actorIsOwner = memberList.members.some(
      (member) => member.email === sessionUser.email && member.role === "owner",
    );
    if (actorIsOwner) {
      const invitationList = await listInvitations(organizationId);
      setInvitations(invitationList.invitations);
    } else {
      setInvitations([]);
    }
  }

  useEffect(() => {
    let cancelled = false;
    switchOrganization(organizationId)
      .then(() => Promise.all([getOrganization(organizationId), listMembers(organizationId)]))
      .then(async ([detail, memberList]) => {
        if (cancelled) {
          return;
        }
        setOrganization(detail.organization);
        setMembers(memberList.members);
        settingsForm.reset({
          name: detail.organization.name,
          timezone: detail.organization.timezone,
        });
        const actorIsOwner = memberList.members.some(
          (member) => member.email === sessionUser.email && member.role === "owner",
        );
        if (actorIsOwner) {
          const invitationList = await listInvitations(organizationId);
          if (!cancelled) {
            setInvitations(invitationList.invitations);
          }
        } else if (!cancelled) {
          setInvitations([]);
        }
      })
      .catch((caught) => {
        if (!cancelled) {
          setError(fieldMessage(caught));
        }
      });
    return () => {
      cancelled = true;
    };
  }, [organizationId, sessionUser.email, settingsForm]);

  if (!organization && !error) {
    return <p role="status">Loading organization…</p>;
  }

  if (!organization) {
    return (
      <div className="flex flex-col gap-8">
        <FormAlert message={error} />
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-8">
      <FormAlert message={error} />
      <FormStatus message={status} />
      {organization ? (
        <p className="text-sm text-zinc-600">
          {organization.slug} · {organization.timezone} · {organization.status}
        </p>
      ) : null}
      {organization ? (
        <p className="text-sm">
          <Link className="underline" href={`/organizations/${organizationId}/apps`}>
            Open published applications
          </Link>
          {" · "}
          <Link className="underline" href={`/organizations/${organizationId}/applications`}>
            Applications
          </Link>
          . Application configuration requires the builder role.
        </p>
      ) : null}
      {organization && !canWrite ? (
        <p role="status">
          This organization is {organization.status}. Settings, invitations and membership changes
          are blocked.
        </p>
      ) : null}
      {members === null ? (
        <p role="status">Loading organization controls…</p>
      ) : isOwner ? (
        <form
          className="flex flex-col gap-4"
          noValidate
          onSubmit={settingsForm.handleSubmit(async (values) => {
            setError(null);
            setStatus(null);
            try {
              const updated = await updateOrganization(organizationId, values);
              setOrganization(updated.organization);
              setStatus("Settings saved.");
            } catch (caught) {
              setError(fieldMessage(caught));
            }
          })}
        >
          <h2 className="text-lg font-medium">Settings</h2>
          <TextField
            label="Name"
            error={settingsForm.formState.errors.name?.message}
            {...settingsForm.register("name")}
          />
          <TextField
            label="Timezone"
            error={settingsForm.formState.errors.timezone?.message}
            {...settingsForm.register("timezone")}
          />
          <Button type="submit" disabled={!canWrite}>
            Save settings
          </Button>
        </form>
      ) : (
        <section className="flex flex-col gap-2" aria-labelledby="settings-heading">
          <h2 id="settings-heading" className="text-lg font-medium">
            Settings
          </h2>
          <p>{organization.name}</p>
          <p>{organization.timezone}</p>
          <p>Only an owner can change organization settings.</p>
        </section>
      )}
      <section className="flex flex-col gap-3" aria-labelledby="member-list-heading">
        <h2 id="member-list-heading" className="text-lg font-medium">
          Members
        </h2>
        {members === null ? (
          <p role="status">Loading members…</p>
        ) : (
          <ul className="flex flex-col gap-3">
            {members.map((member) => (
              <li
                key={member.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded border border-zinc-200 px-3 py-2"
              >
                <span>{member.email}</span>
                <Select
                  id={`role-${member.id}`}
                  label={`Role for ${member.email}`}
                  value={member.role}
                  disabled={!canWrite || !isOwner}
                  options={[
                    { value: "owner", label: "Owner" },
                    { value: "member", label: "Member" },
                  ]}
                  onChange={async (event) => {
                    setError(null);
                    setStatus(null);
                    try {
                      await assignMemberRole(organizationId, member.id, event.target.value);
                      await refresh();
                      setStatus("Role updated.");
                    } catch (caught) {
                      setError(fieldMessage(caught));
                    }
                  }}
                />
                {isOwner && canWrite && !(member.role === "owner" && ownerCount <= 1) ? (
                  <Button
                    type="button"
                    onClick={async () => {
                      setError(null);
                      setStatus(null);
                      try {
                        await revokeMember(organizationId, member.id);
                        await refresh();
                        setStatus("Member removed.");
                      } catch (caught) {
                        setError(fieldMessage(caught));
                      }
                    }}
                  >
                    Remove {member.email}
                  </Button>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </section>
      {isOwner && members !== null ? (
        <PolicyRolesPanel
          organizationId={organizationId}
          members={members}
          canWrite={Boolean(canWrite)}
          onStatus={setStatus}
          onError={setError}
        />
      ) : null}
      {isOwner ? (
        <form
          className="flex flex-col gap-4"
          noValidate
          onSubmit={inviteForm.handleSubmit(async (values) => {
            setError(null);
            setStatus(null);
            try {
              await inviteMember(organizationId, values);
              inviteForm.reset({ email: "", role: "member" });
              await refresh();
              setStatus("Invitation sent.");
            } catch (caught) {
              setError(fieldMessage(caught));
            }
          })}
        >
          <h2 className="text-lg font-medium">Invite member</h2>
          <TextField
            label="Email"
            type="email"
            error={inviteForm.formState.errors.email?.message}
            {...inviteForm.register("email")}
          />
          <Select
            label="Role"
            options={[
              { value: "member", label: "Member" },
              { value: "owner", label: "Owner" },
            ]}
            {...inviteForm.register("role")}
          />
          <Button type="submit" disabled={!canWrite || invitations === null}>
            Send invitation
          </Button>
        </form>
      ) : null}
      {isOwner ? (
        <section className="flex flex-col gap-3" aria-labelledby="invitation-list-heading">
          <h2 id="invitation-list-heading" className="text-lg font-medium">
            Pending invitations
          </h2>
          {invitations === null ? (
            <p role="status">Loading invitations…</p>
          ) : invitations.length === 0 ? (
            <p>No pending invitations.</p>
          ) : (
            <ul className="flex flex-col gap-3">
              {invitations.map((invitation) => (
                <li
                  key={invitation.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded border border-zinc-200 px-3 py-2"
                >
                  <span>
                    {invitation.email} · {invitation.role}
                  </span>
                  {canWrite ? (
                    <Button
                      type="button"
                      onClick={async () => {
                        setError(null);
                        setStatus(null);
                        try {
                          await revokeInvitation(organizationId, invitation.id);
                          await refresh();
                          setStatus("Invitation revoked.");
                        } catch (caught) {
                          setError(fieldMessage(caught));
                        }
                      }}
                    >
                      Revoke {invitation.email}
                    </Button>
                  ) : null}
                </li>
              ))}
            </ul>
          )}
        </section>
      ) : null}
      {isOwner && canWrite ? (
        <form
          className="flex flex-col gap-4"
          noValidate
          onSubmit={transferForm.handleSubmit(async (values) => {
            setError(null);
            setStatus(null);
            try {
              await transferOwner(organizationId, {
                membershipId: values.membershipId,
                password: values.password,
                totpCode: values.totpCode || undefined,
              });
              transferForm.reset({ membershipId: "", password: "", totpCode: "" });
              await refresh();
              setStatus("Ownership transferred.");
            } catch (caught) {
              setError(fieldMessage(caught));
            }
          })}
        >
          <h2 className="text-lg font-medium">Transfer ownership</h2>
          <Select
            label="New owner"
            options={[
              { value: "", label: "Choose a member" },
              ...transferCandidates.map((member) => ({
                value: member.id,
                label: member.email,
              })),
            ]}
            error={transferForm.formState.errors.membershipId?.message}
            {...transferForm.register("membershipId")}
          />
          <TextField
            id="transfer-password"
            label="Password"
            type="password"
            autoComplete="current-password"
            error={transferForm.formState.errors.password?.message}
            {...transferForm.register("password")}
          />
          {sessionUser.mfaEnabled ? (
            <TextField
              label="Authentication code"
              error={transferForm.formState.errors.totpCode?.message}
              {...transferForm.register("totpCode")}
            />
          ) : null}
          <Button type="submit">Transfer ownership</Button>
        </form>
      ) : null}
      {isOwner && (canWrite || organization?.status === "closing") ? (
        <form
          className="flex flex-col gap-4"
          noValidate
          onSubmit={lifecycleForm.handleSubmit(async (values) => {
            setError(null);
            setStatus(null);
            try {
              const payload = {
                password: values.password,
                totpCode: values.totpCode || undefined,
              };
              const updated = canWrite
                ? await closeOrganization(organizationId, payload)
                : await reopenOrganization(organizationId, payload);
              lifecycleForm.reset({ password: "", totpCode: "" });
              await refresh();
              setOrganization(updated.organization);
              setStatus(canWrite ? "Organization closing." : "Organization reopened.");
            } catch (caught) {
              setError(fieldMessage(caught));
            }
          })}
        >
          <h2 className="text-lg font-medium">
            {canWrite ? "Close organization" : "Reopen organization"}
          </h2>
          <TextField
            id="lifecycle-password"
            label="Confirm password"
            type="password"
            autoComplete="current-password"
            error={lifecycleForm.formState.errors.password?.message}
            {...lifecycleForm.register("password")}
          />
          {sessionUser.mfaEnabled ? (
            <TextField
              label="Confirm authentication code"
              error={lifecycleForm.formState.errors.totpCode?.message}
              {...lifecycleForm.register("totpCode")}
            />
          ) : null}
          <Button type="submit">{canWrite ? "Close organization" : "Reopen organization"}</Button>
        </form>
      ) : null}
      {isOwner &&
      (organization?.status === "active" ||
        organization?.status === "suspended" ||
        organization?.status === "closing") ? (
        <form
          className="flex flex-col gap-4"
          noValidate
          onSubmit={exportForm.handleSubmit(async (values) => {
            setError(null);
            setStatus(null);
            try {
              const exported = await exportOrganization(organizationId, {
                password: values.password,
                totpCode: values.totpCode || undefined,
              });
              exportForm.reset({ password: "", totpCode: "" });
              setOrganization(exported.organization);
              setStatus("Tenant metadata exported.");
            } catch (caught) {
              setError(fieldMessage(caught));
            }
          })}
        >
          <h2 className="text-lg font-medium">Export tenant metadata</h2>
          <TextField
            id="export-password"
            label="Export password"
            type="password"
            autoComplete="current-password"
            error={exportForm.formState.errors.password?.message}
            {...exportForm.register("password")}
          />
          {sessionUser.mfaEnabled ? (
            <TextField
              label="Export authentication code"
              error={exportForm.formState.errors.totpCode?.message}
              {...exportForm.register("totpCode")}
            />
          ) : null}
          <Button type="submit">Export metadata</Button>
        </form>
      ) : null}
      {isOwner && organization?.status === "closing" ? (
        <form
          className="flex flex-col gap-4"
          noValidate
          onSubmit={deletionForm.handleSubmit(async (values) => {
            setError(null);
            setStatus(null);
            try {
              const requested = await requestOrganizationDeletion(organizationId, {
                password: values.password,
                totpCode: values.totpCode || undefined,
              });
              deletionForm.reset({ password: "", totpCode: "" });
              setOrganization(requested.organization);
              setStatus("Deletion requested. Organization rows are retained until purge.");
            } catch (caught) {
              setError(fieldMessage(caught));
            }
          })}
        >
          <h2 className="text-lg font-medium">Request deletion</h2>
          {organization.pendingDeletionRequestId ? (
            <p role="status">
              A deletion request is pending. Reopen the organization to cancel it.
            </p>
          ) : (
            <p>
              Close is complete. Export metadata first, then request deletion. Rows are not removed
              by this request.
            </p>
          )}
          <TextField
            id="deletion-password"
            label="Deletion password"
            type="password"
            autoComplete="current-password"
            error={deletionForm.formState.errors.password?.message}
            {...deletionForm.register("password")}
          />
          {sessionUser.mfaEnabled ? (
            <TextField
              label="Deletion authentication code"
              error={deletionForm.formState.errors.totpCode?.message}
              {...deletionForm.register("totpCode")}
            />
          ) : null}
          <Button type="submit" disabled={Boolean(organization.pendingDeletionRequestId)}>
            Request deletion
          </Button>
        </form>
      ) : null}
    </div>
  );
}
