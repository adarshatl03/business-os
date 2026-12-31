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

from applications.models import Application, NavigationItem
from applications.navigation import (
    create_navigation_item,
    delete_navigation_item,
    list_navigation_items,
    reorder_navigation_items,
    update_navigation_item,
)
from applications.serializers import (
    ApplicationCreateSerializer,
    ApplicationListSerializer,
    ApplicationResponseSerializer,
    ApplicationUpdateSerializer,
    NavigationDeleteResponseSerializer,
    NavigationDeleteSerializer,
    NavigationItemCreateSerializer,
    NavigationItemResponseSerializer,
    NavigationItemUpdateSerializer,
    NavigationListSerializer,
    NavigationReorderSerializer,
)
from applications.services import (
    create_application,
    get_application,
    list_applications,
    update_application,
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


def _application_payload(application: Application) -> dict:
    return {
        "id": application.id,
        "organizationId": application.organization_id,
        "workspaceId": application.workspace_id,
        "name": application.name,
        "slug": application.slug,
        "description": application.description,
        "icon": application.icon,
        "status": application.status,
        "draftRevision": application.draft_revision,
        "activeVersionId": application.active_version_id,
    }


def _navigation_payload(item: NavigationItem) -> dict:
    return {
        "id": item.id,
        "applicationId": item.application_id,
        "label": item.label,
        "sortOrder": item.sort_order,
        "targetEntityId": item.target_entity_id,
        "targetViewId": item.target_view_id,
    }


def _raise_validation(exc: DjangoValidationError) -> None:
    message_dict = getattr(exc, "message_dict", {})
    if "application" in message_dict:
        raise NotFound("Application not found.") from exc
    if "navigation" in message_dict:
        raise NotFound("Navigation item not found.") from exc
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


class ApplicationCollectionView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = ApplicationCreateSerializer

    @extend_schema(responses={200: ApplicationListSerializer})
    def get(self, request: Request, organization_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=False,
        )
        return Response(
            ApplicationListSerializer(
                {
                    "applications": [
                        _application_payload(application)
                        for application in list_applications(organization=organization)
                    ],
                    "requestId": _request_id(request),
                }
            ).data
        )

    @method_decorator(csrf_protect)
    @extend_schema(
        request=ApplicationCreateSerializer,
        responses={201: ApplicationResponseSerializer},
    )
    def post(self, request: Request, organization_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=True,
        )
        serializer = ApplicationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            application = create_application(
                actor=actor,
                organization=organization,
                name=serializer.validated_data["name"],
                slug=serializer.validated_data.get("slug"),
                description=serializer.validated_data.get("description", ""),
                icon=serializer.validated_data.get("icon", ""),
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            ApplicationResponseSerializer(
                {
                    "application": _application_payload(application),
                    "requestId": _request_id(request),
                }
            ).data,
            status=201,
        )


class ApplicationDetailView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = ApplicationUpdateSerializer

    @extend_schema(responses={200: ApplicationResponseSerializer})
    def get(self, request: Request, organization_id: UUID, application_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=False,
        )
        try:
            application = get_application(
                organization=organization,
                application_id=application_id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            ApplicationResponseSerializer(
                {
                    "application": _application_payload(application),
                    "requestId": _request_id(request),
                }
            ).data
        )

    @method_decorator(csrf_protect)
    @extend_schema(
        request=ApplicationUpdateSerializer,
        responses={200: ApplicationResponseSerializer},
    )
    def patch(
        self,
        request: Request,
        organization_id: UUID,
        application_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=True,
        )
        serializer = ApplicationUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            application = update_application(
                actor=actor,
                organization=organization,
                application_id=application_id,
                expected_draft_revision=serializer.validated_data["expectedDraftRevision"],
                name=serializer.validated_data.get("name"),
                description=serializer.validated_data.get("description"),
                icon=serializer.validated_data.get("icon"),
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            ApplicationResponseSerializer(
                {
                    "application": _application_payload(application),
                    "requestId": _request_id(request),
                }
            ).data
        )


class NavigationCollectionView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = NavigationItemCreateSerializer

    @extend_schema(responses={200: NavigationListSerializer})
    def get(self, request: Request, organization_id: UUID, application_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=False,
        )
        try:
            application, items = list_navigation_items(
                organization=organization,
                application_id=application_id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            NavigationListSerializer(
                {
                    "applicationId": application.id,
                    "draftRevision": application.draft_revision,
                    "items": [_navigation_payload(item) for item in items],
                    "requestId": _request_id(request),
                }
            ).data
        )

    @method_decorator(csrf_protect)
    @extend_schema(
        request=NavigationItemCreateSerializer,
        responses={201: NavigationItemResponseSerializer},
    )
    def post(self, request: Request, organization_id: UUID, application_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=True,
        )
        serializer = NavigationItemCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            application, item = create_navigation_item(
                actor=actor,
                organization=organization,
                application_id=application_id,
                expected_draft_revision=serializer.validated_data["expectedDraftRevision"],
                label=serializer.validated_data["label"],
                sort_order=serializer.validated_data.get("sortOrder"),
                target_entity_id=serializer.validated_data.get("targetEntityId"),
                target_view_id=serializer.validated_data.get("targetViewId"),
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            NavigationItemResponseSerializer(
                {
                    "applicationId": application.id,
                    "draftRevision": application.draft_revision,
                    "item": _navigation_payload(item),
                    "requestId": _request_id(request),
                }
            ).data,
            status=201,
        )


class NavigationDetailView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = NavigationItemUpdateSerializer

    @method_decorator(csrf_protect)
    @extend_schema(
        request=NavigationItemUpdateSerializer,
        responses={200: NavigationItemResponseSerializer},
    )
    def patch(
        self,
        request: Request,
        organization_id: UUID,
        application_id: UUID,
        item_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=True,
        )
        serializer = NavigationItemUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            application, item = update_navigation_item(
                actor=actor,
                organization=organization,
                application_id=application_id,
                item_id=item_id,
                expected_draft_revision=serializer.validated_data["expectedDraftRevision"],
                label=serializer.validated_data.get("label"),
                sort_order=serializer.validated_data.get("sortOrder"),
                target_entity_id=serializer.validated_data.get("targetEntityId"),
                target_view_id=serializer.validated_data.get("targetViewId"),
                clear_entity=(
                    "targetEntityId" in serializer.validated_data
                    and serializer.validated_data["targetEntityId"] is None
                ),
                clear_view=(
                    "targetViewId" in serializer.validated_data
                    and serializer.validated_data["targetViewId"] is None
                ),
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            NavigationItemResponseSerializer(
                {
                    "applicationId": application.id,
                    "draftRevision": application.draft_revision,
                    "item": _navigation_payload(item),
                    "requestId": _request_id(request),
                }
            ).data
        )

    @method_decorator(csrf_protect)
    @extend_schema(
        request=NavigationDeleteSerializer,
        responses={200: NavigationDeleteResponseSerializer},
    )
    def delete(
        self,
        request: Request,
        organization_id: UUID,
        application_id: UUID,
        item_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=True,
        )
        serializer = NavigationDeleteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            application = delete_navigation_item(
                actor=actor,
                organization=organization,
                application_id=application_id,
                item_id=item_id,
                expected_draft_revision=serializer.validated_data["expectedDraftRevision"],
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            NavigationDeleteResponseSerializer(
                {
                    "applicationId": application.id,
                    "draftRevision": application.draft_revision,
                    "requestId": _request_id(request),
                }
            ).data
        )


class NavigationReorderView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = NavigationReorderSerializer

    @method_decorator(csrf_protect)
    @extend_schema(
        request=NavigationReorderSerializer,
        responses={200: NavigationListSerializer},
    )
    def post(self, request: Request, organization_id: UUID, application_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=True,
        )
        serializer = NavigationReorderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            application, items = reorder_navigation_items(
                actor=actor,
                organization=organization,
                application_id=application_id,
                expected_draft_revision=serializer.validated_data["expectedDraftRevision"],
                item_ids=serializer.validated_data["itemIds"],
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            NavigationListSerializer(
                {
                    "applicationId": application.id,
                    "draftRevision": application.draft_revision,
                    "items": [_navigation_payload(item) for item in items],
                    "requestId": _request_id(request),
                }
            ).data
        )
