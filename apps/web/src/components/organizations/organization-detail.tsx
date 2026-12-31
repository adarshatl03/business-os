"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { FormAlert, FormStatus } from "@/components/identity/identity-shell";
import { Button, Select, TextField } from "@/components/ui/form-controls";
import { IdentityApiError, type SessionUser } from "@/lib/identity-api";
import {
  assignMemberRole,
  closeOrganization,
  getOrganization,
  inviteMember,
  listMembers,
  reopenOrganization,
  switchOrganization,
  transferOwner,
  updateOrganization,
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
  const actorMembership = members?.find((member) => member.email === sessionUser.email);
  const isOwner = actorMembership?.role === "owner";
  const canWrite = organization?.status === "active";
  const transferCandidates =
    members?.filter((member) => member.role === "member" && member.email !== sessionUser.email) ??
    [];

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
  }

  useEffect(() => {
    let cancelled = false;
    switchOrganization(organizationId)
      .then(() => Promise.all([getOrganization(organizationId), listMembers(organizationId)]))
      .then(([detail, memberList]) => {
        if (!cancelled) {
          setOrganization(detail.organization);
          setMembers(memberList.members);
          settingsForm.reset({
            name: detail.organization.name,
            timezone: detail.organization.timezone,
          });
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
  }, [organizationId, settingsForm]);

  if (!organization && !error) {
    return <p role="status">Loading organization…</p>;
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
      {organization && !canWrite ? (
        <p role="status">
          This organization is {organization.status}. Settings, invitations and membership changes
          are blocked.
        </p>
      ) : null}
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
              </li>
            ))}
          </ul>
        )}
      </section>
      <form
        className="flex flex-col gap-4"
        noValidate
        onSubmit={inviteForm.handleSubmit(async (values) => {
          setError(null);
          setStatus(null);
          try {
            await inviteMember(organizationId, values);
            inviteForm.reset({ email: "", role: "member" });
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
        <Button type="submit" disabled={!canWrite || !isOwner}>
          Send invitation
        </Button>
      </form>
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
    </div>
  );
}
