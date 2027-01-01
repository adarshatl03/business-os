"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { FormAlert } from "@/components/identity/identity-shell";
import { listRuntimeApplications, type RuntimeApplicationSummary } from "@/lib/application-api";
import { IdentityApiError } from "@/lib/identity-api";
import { switchOrganization } from "@/lib/organization-api";

function runtimeMessage(error: unknown): string {
  if (error instanceof IdentityApiError) {
    if (error.status === 404) {
      return "This organization is not available.";
    }
    return error.message;
  }
  return "The request could not be completed.";
}

export function ApplicationLauncher({ organizationId }: { organizationId: string }) {
  const [applications, setApplications] = useState<RuntimeApplicationSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    switchOrganization(organizationId)
      .then(() => listRuntimeApplications(organizationId))
      .then((payload) => {
        if (!cancelled) {
          setApplications(payload.applications);
        }
      })
      .catch((caught) => {
        if (!cancelled) {
          setError(runtimeMessage(caught));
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
      {applications === null && !error ? (
        <p role="status">Loading published applications…</p>
      ) : null}
      {applications ? (
        applications.length === 0 ? (
          <p>No published applications are available.</p>
        ) : (
          <ul className="flex flex-col gap-2">
            {applications.map((application) => (
              <li key={application.id}>
                <Link
                  className="underline"
                  href={`/organizations/${organizationId}/apps/${application.id}`}
                >
                  {application.name}
                </Link>
              </li>
            ))}
          </ul>
        )
      ) : null}
    </div>
  );
}
