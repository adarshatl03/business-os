"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { FormAlert, FormStatus } from "@/components/identity/identity-shell";
import { Button, TextField } from "@/components/ui/form-controls";
import { IdentityApiError } from "@/lib/identity-api";
import {
  createOrganization,
  listOrganizations,
  switchOrganization,
  type Organization,
} from "@/lib/organization-api";

const createSchema = z.object({
  name: z.string().min(1, "Enter an organization name."),
  slug: z
    .string()
    .regex(/^[a-z0-9]+(?:-[a-z0-9]+)*$/, "Use lowercase letters, numbers and hyphens."),
});

function fieldMessage(error: unknown): string {
  if (error instanceof IdentityApiError) {
    return error.fields[0]?.message ?? error.message;
  }
  return "The request could not be completed.";
}

export function OrganizationHome() {
  const router = useRouter();
  const [organizations, setOrganizations] = useState<Organization[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState<string | null>(null);
  const form = useForm<z.infer<typeof createSchema>>({
    resolver: zodResolver(createSchema),
    defaultValues: { name: "", slug: "" },
  });

  useEffect(() => {
    let cancelled = false;
    listOrganizations()
      .then((result) => {
        if (!cancelled) {
          setOrganizations(result.organizations);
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
  }, []);

  return (
    <div className="flex flex-col gap-8">
      <FormAlert message={error} />
      <FormStatus message={status} />
      <section className="flex flex-col gap-3" aria-labelledby="org-list-heading">
        <h2 id="org-list-heading" className="text-lg font-medium">
          Your organizations
        </h2>
        {organizations === null ? (
          <p role="status">Loading organizations…</p>
        ) : organizations.length === 0 ? (
          <p>No organizations yet. Create one to continue.</p>
        ) : (
          <ul className="flex flex-col gap-3">
            {organizations.map((organization) => (
              <li
                key={organization.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded border border-zinc-200 px-3 py-2"
              >
                <div>
                  <p className="font-medium">{organization.name}</p>
                  <p className="text-sm text-zinc-600">
                    {organization.slug} · {organization.status}
                  </p>
                </div>
                <div className="flex gap-3">
                  <Button
                    type="button"
                    onClick={async () => {
                      setError(null);
                      try {
                        await switchOrganization(organization.id);
                        setStatus(`Switched to ${organization.name}.`);
                        router.push(`/organizations/${organization.id}`);
                      } catch (caught) {
                        setError(fieldMessage(caught));
                      }
                    }}
                  >
                    Open
                  </Button>
                  <Link
                    className="self-center underline"
                    href={`/organizations/${organization.id}`}
                  >
                    Settings
                  </Link>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
      <form
        className="flex flex-col gap-4"
        noValidate
        onSubmit={form.handleSubmit(async (values) => {
          setError(null);
          setStatus(null);
          try {
            const created = await createOrganization(values);
            await switchOrganization(created.organization.id);
            setStatus("Organization created.");
            router.push(`/organizations/${created.organization.id}`);
          } catch (caught) {
            setError(fieldMessage(caught));
          }
        })}
      >
        <h2 className="text-lg font-medium">Create organization</h2>
        <TextField
          label="Name"
          error={form.formState.errors.name?.message}
          {...form.register("name")}
        />
        <TextField
          label="Slug"
          error={form.formState.errors.slug?.message}
          {...form.register("slug")}
        />
        <Button type="submit">Create organization</Button>
      </form>
    </div>
  );
}
