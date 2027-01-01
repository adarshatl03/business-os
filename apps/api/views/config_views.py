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

from identity.authentication import SessionAuthenticationWithChallenge
from identity.models import User
from tenancy.access import require_authorized
from tenancy.lifecycle import require_organization_action
from views.http_services import (
    create_entity_view,
    get_draft_view_preview,
    get_entity_view,
    list_entity_forms_for_views,
    list_entity_views,
    update_entity_view_draft,
)
from views.models import View
from views.serializers import (
    ViewCreateSerializer,
    ViewDraftUpdateSerializer,
    ViewListSerializer,
    ViewPreviewSerializer,
    ViewResponseSerializer,
)


def _require_actor(request: Request) -> User:
    actor = request.user
    if not isinstance(actor, User) or not actor.is_authenticated:
        raise NotAuthenticated("Authentication required.")
    return actor


def _request_id(request: Request) -> str:
    return getattr(request, "request_id", "")


def _view_payload(view: View) -> dict:
    return {
        "id": view.id,
        "organizationId": view.organization_id,
        "applicationId": view.application_id,
        "entityId": view.entity_id,
        "name": view.name,
        "alias": view.alias,
        "status": view.status,
        "draftRevision": view.draft_revision,
        "draftDefinition": view.draft_definition,
        "activeVersionId": view.active_version_id,
    }


def _raise_validation(exc: DjangoValidationError) -> None:
    message_dict = getattr(exc, "message_dict", {})
    if "application" in message_dict:
        raise NotFound("Application not found.") from exc
    if "entity" in message_dict:
        raise NotFound("Entity not found.") from exc
    if "view" in message_dict and message_dict.get("view") == ["View not found."]:
        raise NotFound("View not found.") from exc
    if hasattr(exc, "message_dict"):
        raise ValidationError(exc.message_dict) from exc
    raise ValidationError({"non_field_errors": exc.messages}) from exc


def _require_application_access(*, actor: User, organization_id: UUID, write: bool):
    organization, membership = require_authorized(
        actor=actor,
        organization_id=organization_id,
        action="application.configure",
    )
    if write:
        require_organization_action(organization, "applications")
    return organization, membership


class EntityViewCollectionView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = ViewCreateSerializer

    @extend_schema(responses={200: ViewListSerializer})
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
            application, entity, views = list_entity_views(
                organization=organization,
                application_id=application_id,
                entity_id=entity_id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            ViewListSerializer(
                {
                    "applicationId": application.id,
                    "entityId": entity.id,
                    "draftRevision": application.draft_revision,
                    "entityDraftRevision": entity.draft_revision,
                    "views": [_view_payload(view) for view in views],
                    "forms": list_entity_forms_for_views(
                        organization=organization,
                        entity=entity,
                    ),
                    "requestId": _request_id(request),
                }
            ).data
        )

    @method_decorator(csrf_protect)
    @extend_schema(request=ViewCreateSerializer, responses={201: ViewResponseSerializer})
    def post(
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
        serializer = ViewCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            application, entity, view = create_entity_view(
                actor=actor,
                organization=organization,
                application_id=application_id,
                entity_id=entity_id,
                expected_draft_revision=data["expectedDraftRevision"],
                name=data["name"],
                alias=data.get("alias"),
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            ViewResponseSerializer(
                {
                    "applicationId": application.id,
                    "entityId": entity.id,
                    "draftRevision": application.draft_revision,
                    "entityDraftRevision": entity.draft_revision,
                    "view": _view_payload(view),
                    "requestId": _request_id(request),
                }
            ).data,
            status=201,
        )


class ApplicationViewDetailView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = ViewDraftUpdateSerializer

    @extend_schema(responses={200: ViewResponseSerializer})
    def get(
        self,
        request: Request,
        organization_id: UUID,
        application_id: UUID,
        view_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=False,
        )
        try:
            application, entity, view = get_entity_view(
                organization=organization,
                application_id=application_id,
                view_id=view_id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            ViewResponseSerializer(
                {
                    "applicationId": application.id,
                    "entityId": entity.id,
                    "draftRevision": application.draft_revision,
                    "entityDraftRevision": entity.draft_revision,
                    "view": _view_payload(view),
                    "requestId": _request_id(request),
                }
            ).data
        )

    @method_decorator(csrf_protect)
    @extend_schema(
        request=ViewDraftUpdateSerializer,
        responses={200: ViewResponseSerializer},
    )
    def patch(
        self,
        request: Request,
        organization_id: UUID,
        application_id: UUID,
        view_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=True,
        )
        serializer = ViewDraftUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            application, entity, view = update_entity_view_draft(
                actor=actor,
                organization=organization,
                application_id=application_id,
                view_id=view_id,
                expected_draft_revision=data["expectedDraftRevision"],
                definition=data["definition"],
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            ViewResponseSerializer(
                {
                    "applicationId": application.id,
                    "entityId": entity.id,
                    "draftRevision": application.draft_revision,
                    "entityDraftRevision": entity.draft_revision,
                    "view": _view_payload(view),
                    "requestId": _request_id(request),
                }
            ).data
        )


class DraftViewPreviewView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = ViewPreviewSerializer

    @extend_schema(responses={200: ViewPreviewSerializer})
    def get(
        self,
        request: Request,
        organization_id: UUID,
        application_id: UUID,
        view_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=False,
        )
        try:
            payload = get_draft_view_preview(
                organization=organization,
                application_id=application_id,
                view_id=view_id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(ViewPreviewSerializer({**payload, "requestId": _request_id(request)}).data)
