from __future__ import annotations

from uuid import UUID

from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.exceptions import NotAuthenticated, NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from applications.exceptions import DraftInvalid, MigrationRequired
from applications.lifecycle import (
    archive_application,
    republish_application,
    unpublish_application,
)
from applications.migration_execute import execute_schema_migration
from applications.migration_history import get_schema_migration_run, list_schema_migration_history
from applications.migration_preview import approve_schema_migration, preview_schema_migration
from applications.migration_recovery import verify_application_recovery
from applications.models import Application, ApplicationVersion, NavigationItem
from applications.navigation import (
    create_navigation_item,
    delete_navigation_item,
    list_navigation_items,
    reorder_navigation_items,
    update_navigation_item,
)
from applications.preview import DEFAULT_PREVIEW_MODE, preview_application_draft
from applications.publish import publish_application
from applications.rollback import rollback_application_version
from applications.schema_compat import classify_application_schema_changes
from applications.serializers import (
    ApplicationCreateSerializer,
    ApplicationLifecycleSerializer,
    ApplicationListSerializer,
    ApplicationPreviewSerializer,
    ApplicationPublishResponseSerializer,
    ApplicationPublishSerializer,
    ApplicationResponseSerializer,
    ApplicationRollbackSerializer,
    ApplicationUpdateSerializer,
    ApplicationVersionListSerializer,
    DraftValidationSerializer,
    MigrationHistorySerializer,
    MigrationPreviewRequestSerializer,
    MigrationPreviewSerializer,
    MigrationRecoverySerializer,
    MigrationRunResponseSerializer,
    NavigationDeleteResponseSerializer,
    NavigationDeleteSerializer,
    NavigationItemCreateSerializer,
    NavigationItemResponseSerializer,
    NavigationItemUpdateSerializer,
    NavigationListSerializer,
    NavigationReorderSerializer,
    SchemaChangeReportSerializer,
)
from applications.services import (
    create_application,
    get_application,
    list_application_versions,
    list_applications,
    update_application,
)
from applications.validation import validate_application_draft
from identity.authentication import SessionAuthenticationWithChallenge
from identity.models import User
from records.access import require_record_action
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


def _messages_include(value: object, expected: str) -> bool:
    if isinstance(value, (list, tuple)):
        return any(str(item) == expected for item in value)
    return str(value) == expected


def _raise_validation(exc: DjangoValidationError) -> None:
    message_dict = getattr(exc, "message_dict", {})
    if _messages_include(message_dict.get("application"), "Application not found."):
        raise NotFound("Application not found.") from exc
    if _messages_include(message_dict.get("preview"), "Preview not found."):
        raise NotFound("Preview not found.") from exc
    if _messages_include(message_dict.get("run"), "Migration run not found."):
        raise NotFound("Migration run not found.") from exc
    if "navigation" in message_dict:
        raise NotFound("Navigation item not found.") from exc
    if hasattr(exc, "message_dict"):
        raise ValidationError(exc.message_dict) from exc
    raise ValidationError({"non_field_errors": exc.messages}) from exc


def _require_application_access(
    *,
    actor: User,
    organization_id: UUID,
    write: bool,
    action: str = "application.configure",
) -> tuple:
    organization, membership = require_authorized(
        actor=actor,
        organization_id=organization_id,
        action=action,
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


class ApplicationSchemaChangeView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = SchemaChangeReportSerializer

    @extend_schema(responses={200: SchemaChangeReportSerializer})
    def get(self, request: Request, organization_id: UUID, application_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=False,
        )
        try:
            result = classify_application_schema_changes(
                organization=organization,
                application_id=application_id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            SchemaChangeReportSerializer({**result, "requestId": _request_id(request)}).data
        )


class ApplicationMigrationPreviewView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = MigrationPreviewSerializer

    @method_decorator(csrf_protect)
    @extend_schema(
        request=MigrationPreviewRequestSerializer,
        responses={200: MigrationPreviewSerializer},
    )
    def post(self, request: Request, organization_id: UUID, application_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=True,
        )
        serializer = MigrationPreviewRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            result = preview_schema_migration(
                actor=actor,
                organization=organization,
                application_id=application_id,
                expected_draft_revision=serializer.validated_data["expectedDraftRevision"],
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            MigrationPreviewSerializer({**result, "requestId": _request_id(request)}).data
        )


class ApplicationMigrationApproveView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = MigrationPreviewSerializer

    @method_decorator(csrf_protect)
    @extend_schema(
        request=MigrationPreviewRequestSerializer,
        responses={200: MigrationPreviewSerializer},
    )
    def post(
        self,
        request: Request,
        organization_id: UUID,
        application_id: UUID,
        preview_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=True,
        )
        serializer = MigrationPreviewRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            result = approve_schema_migration(
                actor=actor,
                organization=organization,
                application_id=application_id,
                preview_id=preview_id,
                expected_draft_revision=serializer.validated_data["expectedDraftRevision"],
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            MigrationPreviewSerializer({**result, "requestId": _request_id(request)}).data
        )


class ApplicationMigrationHistoryView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = MigrationHistorySerializer

    @extend_schema(responses={200: MigrationHistorySerializer})
    def get(
        self,
        request: Request,
        organization_id: UUID,
        application_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=False,
        )
        try:
            result = list_schema_migration_history(
                organization=organization,
                application_id=application_id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            MigrationHistorySerializer({**result, "requestId": _request_id(request)}).data
        )


class ApplicationMigrationRunView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = MigrationRunResponseSerializer

    @extend_schema(responses={200: MigrationRunResponseSerializer})
    def get(
        self,
        request: Request,
        organization_id: UUID,
        application_id: UUID,
        run_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=False,
        )
        try:
            result = get_schema_migration_run(
                organization=organization,
                application_id=application_id,
                run_id=run_id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            MigrationRunResponseSerializer({**result, "requestId": _request_id(request)}).data
        )


class ApplicationMigrationRecoveryView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = MigrationRecoverySerializer

    @extend_schema(responses={200: MigrationRecoverySerializer})
    def get(
        self,
        request: Request,
        organization_id: UUID,
        application_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=False,
        )
        try:
            result = verify_application_recovery(
                organization=organization,
                application_id=application_id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            MigrationRecoverySerializer({**result, "requestId": _request_id(request)}).data
        )


class ApplicationMigrationExecuteView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = ApplicationPublishResponseSerializer

    @method_decorator(csrf_protect)
    @extend_schema(
        request=MigrationPreviewRequestSerializer,
        responses={200: ApplicationPublishResponseSerializer},
    )
    def post(
        self,
        request: Request,
        organization_id: UUID,
        application_id: UUID,
        preview_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=True,
            action="application.publish",
        )
        serializer = MigrationPreviewRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            application, version, _report = execute_schema_migration(
                actor=actor,
                organization=organization,
                application_id=application_id,
                preview_id=preview_id,
                expected_draft_revision=serializer.validated_data["expectedDraftRevision"],
            )
        except DraftInvalid, MigrationRequired:
            raise
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            ApplicationPublishResponseSerializer(
                {
                    "application": _application_payload(application),
                    "version": {
                        "id": version.id,
                        "applicationId": version.application_id,
                        "sequence": version.sequence,
                        "sourceDraftRevision": version.source_draft_revision,
                        "checksum": version.checksum,
                        "publishedAt": version.published_at,
                    },
                    "requestId": _request_id(request),
                }
            ).data
        )


class ApplicationVersionListView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = ApplicationVersionListSerializer

    @extend_schema(responses={200: ApplicationVersionListSerializer})
    def get(self, request: Request, organization_id: UUID, application_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=False,
        )
        try:
            application, versions = list_application_versions(
                organization=organization,
                application_id=application_id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            ApplicationVersionListSerializer(
                {
                    "applicationId": application.id,
                    "versions": [
                        {
                            "id": version.id,
                            "applicationId": version.application_id,
                            "sequence": version.sequence,
                            "sourceDraftRevision": version.source_draft_revision,
                            "checksum": version.checksum,
                            "publishedAt": version.published_at,
                        }
                        for version in versions
                    ],
                    "requestId": _request_id(request),
                }
            ).data
        )


class ApplicationPreviewView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = ApplicationPreviewSerializer

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name="mode",
                type=str,
                location=OpenApiParameter.QUERY,
                required=False,
                description="synthetic (default) or live read-only preview.",
            )
        ],
        responses={200: ApplicationPreviewSerializer},
    )
    def get(self, request: Request, organization_id: UUID, application_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=False,
        )
        mode = request.query_params.get("mode", DEFAULT_PREVIEW_MODE)
        decision = None
        if mode == "live":
            organization, membership, decision = require_record_action(
                actor=actor,
                organization_id=organization_id,
                action="record.read",
            )
        try:
            result = preview_application_draft(
                organization=organization,
                application_id=application_id,
                mode=mode,
                actor=actor,
                membership=membership,
                decision=decision,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            ApplicationPreviewSerializer({**result, "requestId": _request_id(request)}).data
        )


class ApplicationValidateView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = DraftValidationSerializer

    @method_decorator(csrf_protect)
    @extend_schema(request=None, responses={200: DraftValidationSerializer})
    def post(self, request: Request, organization_id: UUID, application_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=False,
        )
        try:
            result = validate_application_draft(
                organization=organization,
                application_id=application_id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            DraftValidationSerializer({**result, "requestId": _request_id(request)}).data
        )


class ApplicationPublishView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = ApplicationPublishSerializer

    @method_decorator(csrf_protect)
    @extend_schema(
        request=ApplicationPublishSerializer,
        responses={200: ApplicationPublishResponseSerializer},
    )
    def post(self, request: Request, organization_id: UUID, application_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=True,
            action="application.publish",
        )
        serializer = ApplicationPublishSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            application, version = publish_application(
                actor=actor,
                organization=organization,
                application_id=application_id,
                expected_draft_revision=serializer.validated_data["expectedDraftRevision"],
            )
        except DraftInvalid, MigrationRequired:
            raise
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            ApplicationPublishResponseSerializer(
                {
                    "application": _application_payload(application),
                    "version": {
                        "id": version.id,
                        "applicationId": version.application_id,
                        "sequence": version.sequence,
                        "sourceDraftRevision": version.source_draft_revision,
                        "checksum": version.checksum,
                        "publishedAt": version.published_at,
                    },
                    "requestId": _request_id(request),
                }
            ).data
        )


def _lifecycle_response(
    request: Request,
    application: Application,
    version: ApplicationVersion | None = None,
) -> Response:
    payload = {
        "application": _application_payload(application),
        "requestId": _request_id(request),
    }
    if version is not None:
        payload["version"] = {
            "id": version.id,
            "applicationId": version.application_id,
            "sequence": version.sequence,
            "sourceDraftRevision": version.source_draft_revision,
            "checksum": version.checksum,
            "publishedAt": version.published_at,
        }
        return Response(ApplicationPublishResponseSerializer(payload).data)
    return Response(ApplicationResponseSerializer(payload).data)


class ApplicationUnpublishView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = ApplicationLifecycleSerializer

    @method_decorator(csrf_protect)
    @extend_schema(
        request=ApplicationLifecycleSerializer,
        responses={200: ApplicationResponseSerializer},
    )
    def post(self, request: Request, organization_id: UUID, application_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=True,
            action="application.publish",
        )
        serializer = ApplicationLifecycleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            application = unpublish_application(
                actor=actor,
                organization=organization,
                application_id=application_id,
                expected_draft_revision=serializer.validated_data["expectedDraftRevision"],
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return _lifecycle_response(request, application)


class ApplicationArchiveView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = ApplicationLifecycleSerializer

    @method_decorator(csrf_protect)
    @extend_schema(
        request=ApplicationLifecycleSerializer,
        responses={200: ApplicationResponseSerializer},
    )
    def post(self, request: Request, organization_id: UUID, application_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=True,
            action="application.publish",
        )
        serializer = ApplicationLifecycleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            application = archive_application(
                actor=actor,
                organization=organization,
                application_id=application_id,
                expected_draft_revision=serializer.validated_data["expectedDraftRevision"],
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return _lifecycle_response(request, application)


class ApplicationRepublishView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = ApplicationLifecycleSerializer

    @method_decorator(csrf_protect)
    @extend_schema(
        request=ApplicationLifecycleSerializer,
        responses={200: ApplicationPublishResponseSerializer},
    )
    def post(self, request: Request, organization_id: UUID, application_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=True,
            action="application.publish",
        )
        serializer = ApplicationLifecycleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            application, version = republish_application(
                actor=actor,
                organization=organization,
                application_id=application_id,
                expected_draft_revision=serializer.validated_data["expectedDraftRevision"],
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return _lifecycle_response(request, application, version)


class ApplicationRollbackView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = ApplicationRollbackSerializer

    @method_decorator(csrf_protect)
    @extend_schema(
        request=ApplicationRollbackSerializer,
        responses={200: ApplicationPublishResponseSerializer},
    )
    def post(self, request: Request, organization_id: UUID, application_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=True,
            action="application.publish",
        )
        serializer = ApplicationRollbackSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            application, version = rollback_application_version(
                actor=actor,
                organization=organization,
                application_id=application_id,
                expected_draft_revision=serializer.validated_data["expectedDraftRevision"],
                version_id=serializer.validated_data["versionId"],
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return _lifecycle_response(request, application, version)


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
