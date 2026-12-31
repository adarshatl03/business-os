"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { ApplicationStudio } from "@/components/applications/application-studio";
import { fieldMessage } from "@/components/applications/studio-helpers";
import { FormAlert, FormStatus } from "@/components/identity/identity-shell";
import { Button, TextField } from "@/components/ui/form-controls";
import {
  createEntity,
  detachEntity,
  getApplication,
  listEntities,
  type Application,
  type Entity,
} from "@/lib/application-api";
import { switchOrganization } from "@/lib/organization-api";

const createSchema = z.object({
  name: z.string().min(1, "Enter an entity name."),
});

export function ApplicationDetail({
  organizationId,
  applicationId,
}: {
  organizationId: string;
  applicationId: string;
}) {
  const [application, setApplication] = useState<Application | null>(null);
  const [entities, setEntities] = useState<Entity[] | null>(null);
  const [draftRevision, setDraftRevision] = useState(1);
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState<string | null>(null);
  const form = useForm<z.infer<typeof createSchema>>({
    resolver: zodResolver(createSchema),
    defaultValues: { name: "" },
  });

  useEffect(() => {
    let cancelled = false;
    switchOrganization(organizationId)
      .then(() =>
        Promise.all([
          getApplication(organizationId, applicationId),
          listEntities(organizationId, applicationId),
        ]),
      )
      .then(([detail, listed]) => {
        if (cancelled) {
          return;
        }
        setApplication(detail.application);
        setEntities(listed.entities);
        setDraftRevision(listed.draftRevision);
      })
      .catch((caught) => {
        if (!cancelled) {
          setError(fieldMessage(caught));
        }
      });
    return () => {
      cancelled = true;
    };
  }, [organizationId, applicationId]);

  if (!application && !error) {
    return <p role="status">Loading application…</p>;
  }

  return (
    <div className="flex flex-col gap-8">
      <p className="text-sm">
        <Link className="underline" href={`/organizations/${organizationId}/applications`}>
          Applications
        </Link>
      </p>
      <FormAlert message={error} />
      <FormStatus message={status} />
      {application ? (
        <p className="text-sm text-zinc-600">
          {application.slug} · {application.status} · draft revision {draftRevision}
        </p>
      ) : null}
      {application && entities ? (
        <ApplicationStudio
          organizationId={organizationId}
          applicationId={applicationId}
          application={application}
          draftRevision={draftRevision}
          entities={entities}
          onApplicationChange={setApplication}
          onDraftRevisionChange={setDraftRevision}
        />
      ) : null}
      <section className="flex flex-col gap-3">
        <h2 className="text-lg font-medium">Entities</h2>
        <p className="text-sm text-zinc-600">
          Entities define stored records. Field storage metadata is edited separately from form
          layout.
        </p>
        {entities && entities.length === 0 ? <p>No entities yet.</p> : null}
        {entities ? (
          <ul className="flex flex-col gap-3">
            {entities.map((entity) => (
              <li key={entity.id} className="flex flex-wrap items-center gap-3">
                <Link
                  className="underline"
                  href={`/organizations/${organizationId}/applications/${applicationId}/entities/${entity.id}`}
                >
                  {entity.name}
                </Link>
                <span className="text-sm text-zinc-600">{entity.alias}</span>
                <Button
                  type="button"
                  onClick={async () => {
                    setError(null);
                    setStatus(null);
                    try {
                      const detached = await detachEntity(
                        organizationId,
                        applicationId,
                        entity.id,
                        { expectedDraftRevision: draftRevision },
                      );
                      setDraftRevision(detached.draftRevision);
                      setEntities((current) =>
                        (current ?? []).filter((item) => item.id !== entity.id),
                      );
                      setStatus("Entity detached.");
                    } catch (caught) {
                      setError(fieldMessage(caught));
                    }
                  }}
                >
                  Detach {entity.name}
                </Button>
              </li>
            ))}
          </ul>
        ) : null}
      </section>
      {application ? (
        <form
          className="flex flex-col gap-4"
          noValidate
          onSubmit={form.handleSubmit(async (values) => {
            setError(null);
            setStatus(null);
            try {
              const created = await createEntity(organizationId, applicationId, {
                expectedDraftRevision: draftRevision,
                name: values.name,
              });
              setDraftRevision(created.draftRevision);
              setEntities((current) => [...(current ?? []), created.entity]);
              form.reset({ name: "" });
              setStatus("Entity attached.");
            } catch (caught) {
              setError(fieldMessage(caught));
            }
          })}
        >
          <h2 className="text-lg font-medium">Attach entity</h2>
          <TextField
            id="attach-entity-name"
            label="Entity name"
            error={form.formState.errors.name?.message}
            {...form.register("name")}
          />
          <Button type="submit">Attach entity</Button>
        </form>
      ) : null}
    </div>
  );
}
