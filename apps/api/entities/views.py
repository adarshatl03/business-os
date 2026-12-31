from __future__ import annotations

from uuid import UUID

from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import NotAuthenticated, NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from entities.models import Entity
from entities.serializers import (
    EntityCreateSerializer,
    EntityDependenciesSerializer,
    EntityDetachResponseSerializer,
    EntityDetachSerializer,
    EntityListSerializer,
    EntityResponseSerializer,
    EntityUpdateSerializer,
)
from entities.services import (
    attach_entity,
    detach_entity,
    get_application_entity,
    get_entity_dependencies,
    list_application_entities,
    update_application_entity,
)
from identity.authentication import SessionAuthenticationWithChallenge
from identity.models import User
from tenancy.access import require_authorized
from tenancy.lifecycle import require_organization_action


def _require_actor(request: Request) -> User:
    actor = request.user
    if not isinstance(actor, User) or not actor.is_authenticated:
        raise NotAuthenticated("Authentication required.")
    return actor


def _request_id(request: Request) -> str:
    return getattr(request, "request_id", "")


def _entity_payload(entity: Entity) -> dict:
    return {
        "id": entity.id,
        "organizationId": entity.organization_id,
        "applicationId": entity.application_id,
        "name": entity.name,
        "alias": entity.alias,
        "status": entity.status,
        "draftRevision": entity.draft_revision,
        "activeVersionId": entity.active_version_id,
    }


def _raise_validation(exc: DjangoValidationError) -> None:
    message_dict = getattr(exc, "message_dict", {})
    if "application" in message_dict:
        raise NotFound("Application not found.") from exc
    if "entity" in message_dict:
        raise NotFound("Entity not found.") from exc
    if hasattr(exc, "message_dict"):
        raise ValidationError(exc.message_dict) from exc
    raise ValidationError({"non_field_errors": exc.messages}) from exc


def _require_application_access(*, actor: User, organization_id: UUID, write: bool) -> tuple:
    organization, membership = require_authorized(
        actor=actor,
        organization_id=organization_id,
        action="application.configure",
    )
    if write:
        require_organization_action(organization, "applications")
    return organization, membership


class EntityCollectionView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = EntityCreateSerializer

    @extend_schema(responses={200: EntityListSerializer})
    def get(self, request: Request, organization_id: UUID, application_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=False,
        )
        try:
            application, entities = list_application_entities(
                organization=organization,
                application_id=application_id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            EntityListSerializer(
                {
                    "applicationId": application.id,
                    "draftRevision": application.draft_revision,
                    "entities": [_entity_payload(entity) for entity in entities],
                    "requestId": _request_id(request),
                }
            ).data
        )

    @method_decorator(csrf_protect)
    @extend_schema(
        request=EntityCreateSerializer,
        responses={201: EntityResponseSerializer},
    )
    def post(self, request: Request, organization_id: UUID, application_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=True,
        )
        serializer = EntityCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            application, entity = attach_entity(
                actor=actor,
                organization=organization,
                application_id=application_id,
                expected_draft_revision=serializer.validated_data["expectedDraftRevision"],
                name=serializer.validated_data["name"],
                alias=serializer.validated_data.get("alias"),
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            EntityResponseSerializer(
                {
                    "applicationId": application.id,
                    "draftRevision": application.draft_revision,
                    "entity": _entity_payload(entity),
                    "requestId": _request_id(request),
                }
            ).data,
            status=201,
        )


class EntityDetailView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = EntityUpdateSerializer

    @extend_schema(responses={200: EntityResponseSerializer})
    def get(
        self,
        request: Request,
        organization_id: UUID,
        application_id: UUID,
        entity_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=False,
        )
        try:
            application, entity = get_application_entity(
                organization=organization,
                application_id=application_id,
                entity_id=entity_id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            EntityResponseSerializer(
                {
                    "applicationId": application.id,
                    "draftRevision": application.draft_revision,
                    "entity": _entity_payload(entity),
                    "requestId": _request_id(request),
                }
            ).data
        )

    @method_decorator(csrf_protect)
    @extend_schema(
        request=EntityUpdateSerializer,
        responses={200: EntityResponseSerializer},
    )
    def patch(
        self,
        request: Request,
        organization_id: UUID,
        application_id: UUID,
        entity_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=True,
        )
        serializer = EntityUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            application, entity = update_application_entity(
                actor=actor,
                organization=organization,
                application_id=application_id,
                entity_id=entity_id,
                expected_draft_revision=serializer.validated_data["expectedDraftRevision"],
                name=serializer.validated_data["name"],
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            EntityResponseSerializer(
                {
                    "applicationId": application.id,
                    "draftRevision": application.draft_revision,
                    "entity": _entity_payload(entity),
                    "requestId": _request_id(request),
                }
            ).data
        )

    @method_decorator(csrf_protect)
    @extend_schema(
        request=EntityDetachSerializer,
        responses={200: EntityDetachResponseSerializer},
    )
    def delete(
        self,
        request: Request,
        organization_id: UUID,
        application_id: UUID,
        entity_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=True,
        )
        serializer = EntityDetachSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            application = detach_entity(
                actor=actor,
                organization=organization,
                application_id=application_id,
                entity_id=entity_id,
                expected_draft_revision=serializer.validated_data["expectedDraftRevision"],
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            EntityDetachResponseSerializer(
                {
                    "applicationId": application.id,
                    "draftRevision": application.draft_revision,
                    "requestId": _request_id(request),
                }
            ).data
        )


class EntityDependenciesView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = EntityDependenciesSerializer

    @extend_schema(responses={200: EntityDependenciesSerializer})
    def get(
        self,
        request: Request,
        organization_id: UUID,
        application_id: UUID,
        entity_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=False,
        )
        try:
            application, entity, dependencies = get_entity_dependencies(
                organization=organization,
                application_id=application_id,
                entity_id=entity_id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            EntityDependenciesSerializer(
                {
                    "applicationId": application.id,
                    "draftRevision": application.draft_revision,
                    "entityId": entity.id,
                    "navigationItems": dependencies["navigationItems"],
                    "fields": dependencies["fields"],
                    "forms": dependencies["forms"],
                    "views": dependencies["views"],
                    "workflows": dependencies["workflows"],
                    "canDetach": dependencies["canDetach"],
                    "requestId": _request_id(request),
                }
            ).data
        )
