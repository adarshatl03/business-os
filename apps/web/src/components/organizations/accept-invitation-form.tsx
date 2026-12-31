"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { FormAlert, FormStatus } from "@/components/identity/identity-shell";
import { Button, TextField } from "@/components/ui/form-controls";
import { IdentityApiError } from "@/lib/identity-api";
import { acceptInvitation, switchOrganization } from "@/lib/organization-api";

const schema = z.object({
  invitationId: z.uuid("Enter the invitation ID from your email."),
  token: z.string().min(8, "Enter the invitation token."),
});

export function AcceptInvitationForm() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState<string | null>(null);
  const form = useForm<z.infer<typeof schema>>({
    resolver: zodResolver(schema),
    defaultValues: { invitationId: "", token: "" },
  });

  return (
    <form
      className="flex flex-col gap-4"
      noValidate
      onSubmit={form.handleSubmit(async (values) => {
        setError(null);
        setStatus(null);
        try {
          const result = await acceptInvitation(values.invitationId, values.token);
          await switchOrganization(result.membership.organizationId);
          setStatus("Invitation accepted.");
          router.push(`/organizations/${result.membership.organizationId}`);
        } catch (caught) {
          setError(
            caught instanceof IdentityApiError
              ? (caught.fields[0]?.message ?? caught.message)
              : "The request could not be completed.",
          );
        }
      })}
    >
      <FormAlert message={error} />
      <FormStatus message={status} />
      <TextField
        label="Invitation ID"
        error={form.formState.errors.invitationId?.message}
        {...form.register("invitationId")}
      />
      <TextField
        label="Token"
        error={form.formState.errors.token?.message}
        {...form.register("token")}
      />
      <Button type="submit">Accept invitation</Button>
    </form>
  );
}
