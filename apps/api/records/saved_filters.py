from __future__ import annotations

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError

from entities.models import Entity, EntityVersion
from identity.models import User
from policy.authorization import authorize
from policy.resolution import AuthorizationTarget
from records.models import SavedFilter
from records.query_request import validate_query_request
from records.query_services import (
    _query_fields,
    _reject_unreadable_query_fields,
    query_entity_records,
)
from tenancy.models import Membership, Organization


def create_saved_filter(
    *,
    organization: Organization,
    actor: User,
    entity_id: UUID,
    name: str,
    query: Any,
) -> SavedFilter:
    membership, _decision = _authorized_reader(
        organization=organization,
        actor=actor,
        entity_id=entity_id,
    )
    entity = _active_entity(organization=organization, entity_id=entity_id)
    schema_version = _current_schema(organization=organization, entity=entity)
    canonical = _validated_query(
        organization=organization,
        membership=membership,
        entity=entity,
        query=query,
    )
    saved = SavedFilter(
        organization=organization,
        entity=entity,
        owner=actor,
        schema_version=schema_version,
        name=name,
        format_version=SavedFilter.FORMAT_VERSION,
        query=canonical,
    )
    saved.save()
    return saved


def list_saved_filters(
    *,
    organization: Organization,
    actor: User,
    entity_id: UUID,
) -> list[SavedFilter]:
    _authorized_reader(organization=organization, actor=actor, entity_id=entity_id)
    entity = _active_entity(organization=organization, entity_id=entity_id)
    return list(
        SavedFilter.objects.filter(
            organization=organization,
            entity=entity,
            owner=actor,
        ).order_by("name", "id")
    )


def load_saved_filter(
    *,
    organization: Organization,
    actor: User,
    filter_id: UUID,
) -> SavedFilter:
    saved = SavedFilter.objects.filter(
        organization=organization,
        owner=actor,
        pk=filter_id,
    ).first()
    if saved is None:
        raise ValidationError({"filter": "Saved filter not found."})
    membership, _decision = _authorized_reader(
        organization=organization,
        actor=actor,
        entity_id=saved.entity_id,
    )
    if saved.format_version != SavedFilter.FORMAT_VERSION:
        raise ValidationError({"filter": "Saved filter version is incompatible."})
    try:
        saved.query = _validated_query(
            organization=organization,
            membership=membership,
            entity=saved.entity,
            query=saved.query,
        )
    except ValidationError as exc:
        raise ValidationError(
            {"filter": "Saved filter is incompatible with the current schema."}
        ) from exc
    return saved


def delete_saved_filter(
    *,
    organization: Organization,
    actor: User,
    filter_id: UUID,
) -> None:
    saved = SavedFilter.objects.filter(
        organization=organization,
        owner=actor,
        pk=filter_id,
    ).first()
    if saved is None:
        raise ValidationError({"filter": "Saved filter not found."})
    _authorized_reader(
        organization=organization,
        actor=actor,
        entity_id=saved.entity_id,
    )
    saved.delete()


def execute_saved_filter(
    *,
    organization: Organization,
    actor: User,
    filter_id: UUID,
) -> dict[str, Any]:
    saved = load_saved_filter(
        organization=organization,
        actor=actor,
        filter_id=filter_id,
    )
    membership, decision = _authorized_reader(
        organization=organization,
        actor=actor,
        entity_id=saved.entity_id,
    )
    return query_entity_records(
        organization=organization,
        actor=actor,
        membership=membership,
        decision=decision,
        entity_id=saved.entity_id,
        request=_request_query(saved.query),
    )


def _authorized_reader(
    *,
    organization: Organization,
    actor: User,
    entity_id: UUID,
):  # type: ignore[no-untyped-def]
    membership = Membership.objects.filter(
        organization=organization,
        user=actor,
        status=Membership.Status.ACTIVE,
    ).first()
    if membership is None:
        raise ValidationError({"filter": "Saved filters require an active membership."})
    decision = authorize(
        membership=membership,
        action="record.read",
        target=AuthorizationTarget(organization_id=organization.id, entity_id=entity_id),
    )
    if not decision.allowed:
        raise ValidationError({"filter": "Saved filters require record read access."})
    return membership, decision


def _validated_query(
    *,
    organization: Organization,
    membership: Membership,
    entity: Entity,
    query: Any,
) -> dict[str, Any]:
    fields = _query_fields(organization=organization, entity=entity)
    request = _request_query(query)
    _reject_unreadable_query_fields(request, membership=membership, fields=fields)
    return validate_query_request(request, fields=fields)


def _request_query(query: Any) -> Any:
    if not isinstance(query, dict):
        return query
    return {key: value for key, value in query.items() if value is not None}


def _active_entity(*, organization: Organization, entity_id: UUID) -> Entity:
    entity = Entity.objects.filter(
        organization=organization,
        pk=entity_id,
        status=Entity.Status.ACTIVE,
    ).first()
    if entity is None:
        raise ValidationError({"entity": "Entity not found."})
    return entity


def _current_schema(*, organization: Organization, entity: Entity) -> EntityVersion:
    schema_version = entity.active_version
    if schema_version is None:
        schema_version = (
            EntityVersion.objects.filter(organization=organization, entity=entity)
            .order_by("-sequence")
            .first()
        )
    if schema_version is None:
        raise ValidationError({"schemaVersionId": "Schema version not found."})
    return schema_version
