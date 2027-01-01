"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { FormAlert } from "@/components/identity/identity-shell";
import { RecordListScreen } from "@/components/records/record-screens";
import {
  getRuntimeApplication,
  type RuntimeApplication,
  type RuntimeNavigationItem,
} from "@/lib/application-api";
import { IdentityApiError } from "@/lib/identity-api";
import { switchOrganization } from "@/lib/organization-api";

function runtimeMessage(error: unknown): string {
  if (error instanceof IdentityApiError) {
    if (error.status === 404) {
      return "This application is not available.";
    }
    return error.message;
  }
  return "The request could not be completed.";
}

export function runtimeNavHref(
  organizationId: string,
  applicationId: string,
  item: RuntimeNavigationItem,
): string | null {
  if (item.viewId) {
    return `/organizations/${organizationId}/apps/${applicationId}/views/${item.viewId}`;
  }
  if (item.entityId) {
    return `/organizations/${organizationId}/apps/${applicationId}/entities/${item.entityId}`;
  }
  return null;
}

export function ApplicationRuntime({
  organizationId,
  applicationId,
  viewId,
  entityId,
  showList = true,
}: {
  organizationId: string;
  applicationId: string;
  viewId?: string;
  entityId?: string;
  showList?: boolean;
}) {
  const [application, setApplication] = useState<RuntimeApplication | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    switchOrganization(organizationId)
      .then(() => getRuntimeApplication(organizationId, applicationId))
      .then((payload) => {
        if (!cancelled) {
          setApplication(payload);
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
  }, [organizationId, applicationId]);

  const selected = application?.navigation.find((item) =>
    viewId ? item.viewId === viewId : entityId ? item.entityId === entityId && !item.viewId : false,
  );
  const unknownTarget = Boolean(application && (viewId || entityId) && !selected);

  return (
    <div className="flex flex-col gap-8">
      <p className="text-sm">
        <Link className="underline" href={`/organizations/${organizationId}/apps`}>
          Published applications
        </Link>
      </p>
      <FormAlert message={error} />
      {application === null && !error ? <p role="status">Loading application…</p> : null}
      {application ? (
        <>
          <div>
            <h2 className="text-2xl font-semibold">{application.name}</h2>
            {application.description ? <p className="text-sm">{application.description}</p> : null}
          </div>
          {application.navigation.length === 0 ? (
            <p>This published application has no navigation items.</p>
          ) : (
            <nav aria-label="Application">
              <ul className="flex flex-col gap-2">
                {application.navigation.map((item) => {
                  const href = runtimeNavHref(organizationId, applicationId, item);
                  return (
                    <li key={`${item.order}-${item.label}`}>
                      {href ? (
                        <Link className="underline" href={href}>
                          {item.label}
                        </Link>
                      ) : (
                        <span>{item.label}</span>
                      )}
                    </li>
                  );
                })}
              </ul>
            </nav>
          )}
          {unknownTarget ? (
            <p role="status">This navigation target is not in the published application.</p>
          ) : null}
          {selected && showList ? (
            <RecordListScreen
              organizationId={organizationId}
              applicationId={applicationId}
              entityId={selected.entityId ?? entityId}
              viewId={selected.viewId ?? viewId}
            />
          ) : null}
        </>
      ) : null}
    </div>
  );
}
