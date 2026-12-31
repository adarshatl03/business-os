"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { fieldMessage } from "@/components/applications/studio-helpers";
import { FieldControl } from "@/components/forms/field-registry";
import { RecordForm } from "@/components/forms/record-form";
import { FormAlert, FormStatus } from "@/components/identity/identity-shell";
import { Button, TextField } from "@/components/ui/form-controls";
import {
  archiveApplication,
  createNavigationItem,
  getApplicationPreview,
  listApplicationVersions,
  listEntityFields,
  listNavigation,
  publishApplication,
  republishApplication,
  rollbackApplication,
  unpublishApplication,
  updateApplication,
  validateApplication,
  type Application,
  type ApplicationPreview,
  type ApplicationPreviewMode,
  type ApplicationVersion,
  type DraftValidationIssue,
  type Entity,
  type EntityField,
  type NavigationItem,
} from "@/lib/application-api";
import { IdentityApiError } from "@/lib/identity-api";

const setupSchema = z.object({
  name: z.string().min(1, "Enter an application name."),
  description: z.string(),
});

const navigationSchema = z.object({
  label: z.string().min(1, "Enter a menu label."),
  targetEntityId: z.string(),
});

export function ApplicationStudio({
  organizationId,
  applicationId,
  application,
  draftRevision,
  entities,
  onApplicationChange,
  onDraftRevisionChange,
}: {
  organizationId: string;
  applicationId: string;
  application: Application;
  draftRevision: number;
  entities: Entity[];
  onApplicationChange: (application: Application) => void;
  onDraftRevisionChange: (draftRevision: number) => void;
}) {
  const archived = application.status === "archived";
  const [versions, setVersions] = useState<ApplicationVersion[] | null>(null);
  const [navigation, setNavigation] = useState<NavigationItem[] | null>(null);
  const [preview, setPreview] = useState<ApplicationPreview | null>(null);
  const [previewMode, setPreviewMode] = useState<ApplicationPreviewMode>("synthetic");
  const [issues, setIssues] = useState<DraftValidationIssue[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState<string | null>(null);
  const [fieldSets, setFieldSets] = useState<Record<string, EntityField[]> | null>(null);
  const [formCheckStatus, setFormCheckStatus] = useState<string | null>(null);
  const setupForm = useForm<z.infer<typeof setupSchema>>({
    resolver: zodResolver(setupSchema),
    defaultValues: { name: application.name, description: application.description },
  });
  const navigationForm = useForm<z.infer<typeof navigationSchema>>({
    resolver: zodResolver(navigationSchema),
    defaultValues: { label: "", targetEntityId: "" },
  });

  useEffect(() => {
    setupForm.reset({ name: application.name, description: application.description });
  }, [application.description, application.name, setupForm]);

  useEffect(() => {
    let cancelled = false;
    Promise.allSettled([
      listApplicationVersions(organizationId, applicationId),
      listNavigation(organizationId, applicationId),
      getApplicationPreview(organizationId, applicationId, "synthetic"),
    ]).then(([history, menu, draftPreview]) => {
      if (cancelled) {
        return;
      }
      const failure = [history, menu, draftPreview].find((result) => result.status === "rejected");
      if (failure && failure.status === "rejected") {
        setError(fieldMessage(failure.reason));
      }
      setVersions(history.status === "fulfilled" ? history.value.versions : []);
      setNavigation(menu.status === "fulfilled" ? menu.value.items : []);
      setPreview(draftPreview.status === "fulfilled" ? draftPreview.value : null);
      setPreviewMode("synthetic");
    });
    return () => {
      cancelled = true;
    };
  }, [applicationId, entities, organizationId]);

  useEffect(() => {
    let cancelled = false;
    Promise.all(
      entities.map(async (entity) => {
        const result = await listEntityFields(organizationId, applicationId, entity.id);
        return [entity.id, result.fields] as const;
      }),
    )
      .then((entries) => {
        if (!cancelled) {
          setFieldSets(Object.fromEntries(entries));
        }
      })
      .catch((caught: unknown) => {
        if (!cancelled) {
          setFieldSets({});
          setError(fieldMessage(caught));
        }
      });
    return () => {
      cancelled = true;
    };
  }, [applicationId, entities, organizationId]);

  async function runLifecycle(
    action: "publish" | "unpublish" | "republish" | "archive",
  ): Promise<void> {
    setError(null);
    setStatus(null);
    const payload = { expectedDraftRevision: draftRevision };
    try {
      if (action === "publish") {
        const published = await publishApplication(organizationId, applicationId, payload);
        onApplicationChange(published.application);
        const history = await listApplicationVersions(organizationId, applicationId);
        setVersions(history.versions);
        setStatus("Application published.");
        return;
      }
      if (action === "republish") {
        const republished = await republishApplication(organizationId, applicationId, payload);
        onApplicationChange(republished.application);
        setStatus("Preserved version republished.");
        return;
      }
      const updated =
        action === "unpublish"
          ? await unpublishApplication(organizationId, applicationId, payload)
          : await archiveApplication(organizationId, applicationId, payload);
      onApplicationChange(updated.application);
      setStatus(action === "unpublish" ? "Application unpublished." : "Application archived.");
    } catch (caught) {
      setError(fieldMessage(caught));
    }
  }

  return (
    <div className="flex flex-col gap-8">
      <FormAlert message={error} />
      <FormStatus message={status} />
      <section className="flex flex-col gap-3">
        <h2 className="text-lg font-medium">Application setup</h2>
        <p className="text-sm text-zinc-600">
          Status {application.status}. Draft revision {draftRevision}.
        </p>
        <form
          className="flex flex-col gap-4"
          noValidate
          onSubmit={setupForm.handleSubmit(async (values) => {
            setError(null);
            setStatus(null);
            try {
              const updated = await updateApplication(organizationId, applicationId, {
                expectedDraftRevision: draftRevision,
                name: values.name,
                description: values.description,
              });
              onApplicationChange(updated.application);
              onDraftRevisionChange(updated.application.draftRevision);
              setStatus("Application updated.");
            } catch (caught) {
              setError(fieldMessage(caught));
            }
          })}
        >
          <TextField
            id="application-setup-name"
            label="Application name"
            disabled={archived}
            error={setupForm.formState.errors.name?.message}
            {...setupForm.register("name")}
          />
          <TextField
            id="application-setup-description"
            label="Description"
            disabled={archived}
            error={setupForm.formState.errors.description?.message}
            {...setupForm.register("description")}
          />
          <Button type="submit" disabled={archived}>
            Save application
          </Button>
        </form>
      </section>
      <section className="flex flex-col gap-3">
        <h2 className="text-lg font-medium">Navigation</h2>
        {navigation && navigation.length === 0 ? <p>No menu items yet.</p> : null}
        {navigation ? (
          <ul className="flex flex-col gap-2">
            {navigation.map((item) => (
              <li key={item.id}>
                {item.label}
                <span className="text-sm text-zinc-600">
                  {item.targetEntityId
                    ? ` · ${entities.find((entity) => entity.id === item.targetEntityId)?.name ?? "entity"}`
                    : ""}
                </span>
              </li>
            ))}
          </ul>
        ) : null}
        <form
          className="flex flex-col gap-4"
          noValidate
          onSubmit={navigationForm.handleSubmit(async (values) => {
            setError(null);
            setStatus(null);
            try {
              const created = await createNavigationItem(organizationId, applicationId, {
                expectedDraftRevision: draftRevision,
                label: values.label,
                targetEntityId: values.targetEntityId || null,
              });
              onDraftRevisionChange(created.draftRevision);
              setNavigation((current) => [...(current ?? []), created.item]);
              navigationForm.reset({ label: "", targetEntityId: "" });
              setStatus("Menu item added.");
            } catch (caught) {
              setError(fieldMessage(caught));
            }
          })}
        >
          <TextField
            id="navigation-label"
            label="Menu label"
            disabled={archived}
            error={navigationForm.formState.errors.label?.message}
            {...navigationForm.register("label")}
          />
          <label className="flex flex-col gap-1 text-sm" htmlFor="navigation-entity">
            Target entity
            <select
              id="navigation-entity"
              className="rounded border border-zinc-300 px-3 py-2"
              disabled={archived}
              {...navigationForm.register("targetEntityId")}
            >
              <option value="">None</option>
              {entities.map((entity) => (
                <option key={entity.id} value={entity.id}>
                  {entity.name}
                </option>
              ))}
            </select>
          </label>
          <Button type="submit" disabled={archived}>
            Add menu item
          </Button>
        </form>
      </section>
      <section className="flex flex-col gap-3">
        <h2 className="text-lg font-medium">Draft preview</h2>
        <p className="text-sm text-zinc-600">
          {previewMode === "live"
            ? "Live preview is read-only. It does not create or change records."
            : "This preview uses synthetic sample values. It does not load or change live records."}
        </p>
        <Button
          type="button"
          onClick={async () => {
            setError(null);
            setStatus(null);
            try {
              const live = await getApplicationPreview(organizationId, applicationId, "live");
              setPreview(live);
              setPreviewMode("live");
              setStatus("Live records previewed read-only.");
            } catch (caught) {
              setError(
                caught instanceof IdentityApiError && caught.status === 403
                  ? "Live preview requires record read access."
                  : fieldMessage(caught),
              );
            }
          }}
        >
          Preview live records
        </Button>
        {preview && preview.entities.length === 0 ? <p>No draft entities to preview.</p> : null}
        {preview ? (
          <ul className="flex flex-col gap-3">
            {preview.entities.map((entity) => (
              <li key={entity.id}>
                <p className="font-medium">{entity.name}</p>
                {preview.mode === "synthetic" ? (
                  entity.fields.length === 0 ? (
                    <p className="text-sm text-zinc-600">No stored fields.</p>
                  ) : (
                    <ul className="flex flex-col gap-3">
                      {entity.fields.map((field) => (
                        <li key={field.id}>
                          <FieldControl
                            field={{
                              id: field.id,
                              label: field.label,
                              fieldType: field.fieldType,
                            }}
                            value={field.sampleValue}
                            disabled
                            readOnly
                          />
                        </li>
                      ))}
                    </ul>
                  )
                ) : null}
                {preview.mode === "live" ? (
                  entity.records.length === 0 ? (
                    <p className="text-sm text-zinc-600">No readable live records.</p>
                  ) : (
                    <ul className="flex flex-col gap-3">
                      {entity.records.map((record) => (
                        <li key={record.id} className="flex flex-col gap-3">
                          <p className="text-sm text-zinc-700">Record {record.id}</p>
                          {entity.fields.map((field) => (
                            <FieldControl
                              key={`${record.id}-${field.id}`}
                              field={{
                                id: `${record.id}-${field.id}`,
                                label: `${field.label} (${record.id})`,
                                fieldType: field.fieldType,
                              }}
                              value={record.data[field.id]}
                              disabled
                              readOnly
                            />
                          ))}
                        </li>
                      ))}
                    </ul>
                  )
                ) : null}
              </li>
            ))}
          </ul>
        ) : (
          <p role="status">Loading draft preview…</p>
        )}
      </section>
      {previewMode === "synthetic" ? (
        <section className="flex flex-col gap-3">
          <h2 className="text-lg font-medium">Synthetic form check</h2>
          <p className="text-sm text-zinc-600">
            This check validates sample values in the browser. It does not create or change live
            records.
          </p>
          {fieldSets === null ? <p role="status">Loading form fields…</p> : null}
          {preview && fieldSets
            ? preview.entities.map((entity) => {
                const fields = fieldSets[entity.id] ?? [];
                if (fields.length === 0) {
                  return null;
                }
                const samples = Object.fromEntries(
                  entity.fields.map((field) => [field.id, field.sampleValue]),
                );
                return (
                  <div key={entity.id} className="flex flex-col gap-3">
                    <p className="font-medium">{entity.name}</p>
                    <RecordForm
                      key={`${entity.id}-${fields.map((field) => field.id).join(",")}`}
                      fields={fields.map((field) => ({
                        id: field.id,
                        label: field.label,
                        fieldType: field.fieldType,
                        required: field.required,
                        readOnly: field.readOnly,
                        options: field.options.map((option) => ({
                          id: option.id,
                          label: option.label,
                        })),
                      }))}
                      defaultValues={samples}
                      submitLabel="Check synthetic values"
                      statusMessage={formCheckStatus}
                      onSubmit={() => {
                        setFormCheckStatus(
                          "Synthetic form is valid. Live records were not changed.",
                        );
                      }}
                    />
                  </div>
                );
              })
            : null}
        </section>
      ) : null}
      <section className="flex flex-col gap-3">
        <h2 className="text-lg font-medium">Validate and publish</h2>
        <div className="flex flex-wrap gap-3">
          <Button
            type="button"
            onClick={async () => {
              setError(null);
              setStatus(null);
              try {
                const result = await validateApplication(organizationId, applicationId);
                setIssues(result.issues);
                setStatus(result.valid ? "Draft is valid." : "Draft has validation issues.");
              } catch (caught) {
                setError(fieldMessage(caught));
              }
            }}
          >
            Validate draft
          </Button>
          <Button
            type="button"
            disabled={archived || application.status === "published"}
            onClick={() => runLifecycle("publish")}
          >
            Publish
          </Button>
          <Button
            type="button"
            disabled={application.status !== "published"}
            onClick={() => runLifecycle("unpublish")}
          >
            Unpublish
          </Button>
          <Button
            type="button"
            disabled={application.status !== "unpublished"}
            onClick={() => runLifecycle("republish")}
          >
            Republish
          </Button>
          <Button type="button" disabled={archived} onClick={() => runLifecycle("archive")}>
            Archive
          </Button>
        </div>
        {issues && issues.length === 0 ? <p>No validation issues.</p> : null}
        {issues && issues.length > 0 ? (
          <ul className="flex flex-col gap-1" aria-label="Validation issues">
            {issues.map((issue) => (
              <li key={`${issue.path}-${issue.code}`}>
                {issue.path}: {issue.message}
              </li>
            ))}
          </ul>
        ) : null}
      </section>
      <section className="flex flex-col gap-3">
        <h2 className="text-lg font-medium">Version history</h2>
        {versions && versions.length === 0 ? <p>No published versions yet.</p> : null}
        {versions ? (
          <ul className="flex flex-col gap-2">
            {versions.map((version) => (
              <li key={version.id}>
                Version {version.sequence} · draft revision {version.sourceDraftRevision}
                {application.activeVersionId === version.id ? " · active" : ""}
                {application.activeVersionId !== version.id && !archived ? (
                  <Button
                    type="button"
                    onClick={async () => {
                      setError(null);
                      setStatus(null);
                      try {
                        const rolled = await rollbackApplication(organizationId, applicationId, {
                          expectedDraftRevision: draftRevision,
                          versionId: version.id,
                        });
                        onApplicationChange(rolled.application);
                        const history = await listApplicationVersions(
                          organizationId,
                          applicationId,
                        );
                        setVersions(history.versions);
                        setStatus(`Rolled back to version ${rolled.version.sequence}.`);
                      } catch (caught) {
                        setError(fieldMessage(caught));
                      }
                    }}
                  >
                    Roll back to version {version.sequence}
                  </Button>
                ) : null}
              </li>
            ))}
          </ul>
        ) : (
          <p role="status">Loading version history…</p>
        )}
      </section>
    </div>
  );
}
