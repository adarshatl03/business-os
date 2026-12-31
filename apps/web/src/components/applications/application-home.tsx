"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { fieldMessage } from "@/components/applications/studio-helpers";
import { FormAlert, FormStatus } from "@/components/identity/identity-shell";
import { Button, TextField } from "@/components/ui/form-controls";
import { createApplication, listApplications, type Application } from "@/lib/application-api";
import { switchOrganization } from "@/lib/organization-api";

const createSchema = z.object({
  name: z.string().min(1, "Enter an application name."),
});

export function ApplicationHome({ organizationId }: { organizationId: string }) {
  const [applications, setApplications] = useState<Application[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState<string | null>(null);
  const [denied, setDenied] = useState(false);
  const form = useForm<z.infer<typeof createSchema>>({
    resolver: zodResolver(createSchema),
    defaultValues: { name: "" },
  });

  useEffect(() => {
    let cancelled = false;
    switchOrganization(organizationId)
      .then(() => listApplications(organizationId))
      .then((payload) => {
        if (!cancelled) {
          setApplications(payload.applications);
        }
      })
      .catch((caught) => {
        if (!cancelled) {
          setError(fieldMessage(caught));
          setDenied(
            caught instanceof Error &&
              "status" in caught &&
              (caught as { status: number }).status === 403,
          );
        }
      });
    return () => {
      cancelled = true;
    };
  }, [organizationId]);

  return (
    <div className="flex flex-col gap-8">
      <p className="text-sm">
        <Link className="underline" href={`/organizations/${organizationId}`}>
          Organization
        </Link>
      </p>
      <FormAlert message={error} />
      <FormStatus message={status} />
      {applications === null && !error ? <p role="status">Loading applications…</p> : null}
      {denied ? (
        <p role="status">Assign the builder role to configure applications and entities.</p>
      ) : null}
      {applications ? (
        <>
          {applications.length === 0 ? (
            <p>No applications yet. Create one to define entities and stored fields.</p>
          ) : (
            <ul className="flex flex-col gap-2">
              {applications.map((application) => (
                <li key={application.id}>
                  <Link
                    className="underline"
                    href={`/organizations/${organizationId}/applications/${application.id}`}
                  >
                    {application.name}
                  </Link>
                  <span className="text-sm text-zinc-600">
                    {" "}
                    · {application.slug} · {application.status}
                  </span>
                </li>
              ))}
            </ul>
          )}
          <form
            className="flex flex-col gap-4"
            noValidate
            onSubmit={form.handleSubmit(async (values) => {
              setError(null);
              setStatus(null);
              try {
                const created = await createApplication(organizationId, { name: values.name });
                setApplications((current) => [...(current ?? []), created.application]);
                form.reset({ name: "" });
                setStatus("Application created.");
              } catch (caught) {
                setError(fieldMessage(caught));
              }
            })}
          >
            <h2 className="text-lg font-medium">Create application</h2>
            <TextField
              id="application-name"
              label="Application name"
              error={form.formState.errors.name?.message}
              {...form.register("name")}
            />
            <Button type="submit">Create application</Button>
          </form>
        </>
      ) : null}
    </div>
  );
}
