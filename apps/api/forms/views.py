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

from forms.http_services import (
    create_entity_form,
    get_entity_form,
    get_entity_form_selection,
    list_entity_forms,
    update_entity_form_draft,
    update_entity_form_selection,
)
from forms.models import Form
from forms.runtime import (
    get_draft_form_runtime,
    get_draft_selected_form_runtime,
    get_published_form_runtime,
    get_published_form_selection,
    get_published_selected_form_runtime,
)
from forms.serializers import (
    FormCreateSerializer,
    FormDraftUpdateSerializer,
    FormListSerializer,
    FormResponseSerializer,
    FormRuntimeSerializer,
    FormSelectionResponseSerializer,
    FormSelectionUpdateSerializer,
    PublishedFormSelectionSerializer,
)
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


def _form_payload(form: Form) -> dict:
    return {
        "id": form.id,
        "organizationId": form.organization_id,
        "applicationId": form.application_id,
        "entityId": form.entity_id,
        "name": form.name,
        "alias": form.alias,
        "status": form.status,
        "draftRevision": form.draft_revision,
        "draftDefinition": form.draft_definition,
        "activeVersionId": form.active_version_id,
    }


def _raise_validation(exc: DjangoValidationError) -> None:
    message_dict = getattr(exc, "message_dict", {})
    if "application" in message_dict:
        raise NotFound("Application not found.") from exc
    if "entity" in message_dict:
        raise NotFound("Entity not found.") from exc
    if "form" in message_dict:
        raise NotFound("Form not found.") from exc
    if "record" in message_dict:
        raise NotFound("Record not found.") from exc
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


class EntityFormCollectionView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = FormCreateSerializer

    @extend_schema(responses={200: FormListSerializer})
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
            application, entity, forms = list_entity_forms(
                organization=organization,
                application_id=application_id,
                entity_id=entity_id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            FormListSerializer(
                {
                    "applicationId": application.id,
                    "entityId": entity.id,
                    "draftRevision": application.draft_revision,
                    "entityDraftRevision": entity.draft_revision,
                    "forms": [_form_payload(form) for form in forms],
                    "requestId": _request_id(request),
                }
            ).data
        )

    @method_decorator(csrf_protect)
    @extend_schema(request=FormCreateSerializer, responses={201: FormResponseSerializer})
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
        serializer = FormCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            application, entity, form = create_entity_form(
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
            FormResponseSerializer(
                {
                    "applicationId": application.id,
                    "entityId": entity.id,
                    "draftRevision": application.draft_revision,
                    "entityDraftRevision": entity.draft_revision,
                    "form": _form_payload(form),
                    "requestId": _request_id(request),
                }
            ).data,
            status=201,
        )


class EntityFormDetailView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = FormDraftUpdateSerializer

    @extend_schema(responses={200: FormResponseSerializer})
    def get(
        self,
        request: Request,
        organization_id: UUID,
        application_id: UUID,
        entity_id: UUID,
        form_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=False,
        )
        try:
            application, entity, form = get_entity_form(
                organization=organization,
                application_id=application_id,
                entity_id=entity_id,
                form_id=form_id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            FormResponseSerializer(
                {
                    "applicationId": application.id,
                    "entityId": entity.id,
                    "draftRevision": application.draft_revision,
                    "entityDraftRevision": entity.draft_revision,
                    "form": _form_payload(form),
                    "requestId": _request_id(request),
                }
            ).data
        )

    @method_decorator(csrf_protect)
    @extend_schema(
        request=FormDraftUpdateSerializer,
        responses={200: FormResponseSerializer},
    )
    def patch(
        self,
        request: Request,
        organization_id: UUID,
        application_id: UUID,
        entity_id: UUID,
        form_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=True,
        )
        serializer = FormDraftUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            application, entity, form = update_entity_form_draft(
                actor=actor,
                organization=organization,
                application_id=application_id,
                entity_id=entity_id,
                form_id=form_id,
                expected_draft_revision=data["expectedDraftRevision"],
                definition=data["definition"],
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            FormResponseSerializer(
                {
                    "applicationId": application.id,
                    "entityId": entity.id,
                    "draftRevision": application.draft_revision,
                    "entityDraftRevision": entity.draft_revision,
                    "form": _form_payload(form),
                    "requestId": _request_id(request),
                }
            ).data
        )


MODE_QUERY = OpenApiParameter(
    name="mode",
    type=str,
    location=OpenApiParameter.QUERY,
    required=True,
    description="Form mode: create, edit or view.",
)
RECORD_QUERY = OpenApiParameter(
    name="recordId",
    type=str,
    location=OpenApiParameter.QUERY,
    required=False,
    description="Record ID required for edit and view modes.",
)
VIEW_QUERY = OpenApiParameter(
    name="viewId",
    type=str,
    location=OpenApiParameter.QUERY,
    required=False,
    description="Optional view ID that selects a configured view form.",
)


def _optional_uuid(value: str | None, *, field: str) -> UUID | None:
    if value in (None, ""):
        return None
    try:
        return UUID(str(value))
    except ValueError as exc:
        raise ValidationError({field: f"{field} must be a UUID."}) from exc


class DraftFormRuntimeView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = FormRuntimeSerializer

    @extend_schema(responses={200: FormRuntimeSerializer}, parameters=[MODE_QUERY])
    def get(
        self,
        request: Request,
        organization_id: UUID,
        application_id: UUID,
        entity_id: UUID,
        form_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=False,
        )
        try:
            payload = get_draft_form_runtime(
                organization=organization,
                application_id=application_id,
                entity_id=entity_id,
                form_id=form_id,
                mode=request.query_params.get("mode"),
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(FormRuntimeSerializer({**payload, "requestId": _request_id(request)}).data)


class EntityFormSelectionView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = FormSelectionUpdateSerializer

    @extend_schema(responses={200: FormSelectionResponseSerializer})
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
            application, entity, selection = get_entity_form_selection(
                organization=organization,
                application_id=application_id,
                entity_id=entity_id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            FormSelectionResponseSerializer(
                {
                    "applicationId": application.id,
                    "entityId": entity.id,
                    "draftRevision": application.draft_revision,
                    "entityDraftRevision": entity.draft_revision,
                    "selection": selection,
                    "requestId": _request_id(request),
                }
            ).data
        )

    @method_decorator(csrf_protect)
    @extend_schema(
        request=FormSelectionUpdateSerializer,
        responses={200: FormSelectionResponseSerializer},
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
        serializer = FormSelectionUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            application, entity, selection = update_entity_form_selection(
                actor=actor,
                organization=organization,
                application_id=application_id,
                entity_id=entity_id,
                expected_draft_revision=data["expectedDraftRevision"],
                selection=data["selection"],
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            FormSelectionResponseSerializer(
                {
                    "applicationId": application.id,
                    "entityId": entity.id,
                    "draftRevision": application.draft_revision,
                    "entityDraftRevision": entity.draft_revision,
                    "selection": selection,
                    "requestId": _request_id(request),
                }
            ).data
        )


class DraftSelectedFormRuntimeView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = FormRuntimeSerializer

    @extend_schema(
        responses={200: FormRuntimeSerializer},
        parameters=[MODE_QUERY, VIEW_QUERY],
    )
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
            payload = get_draft_selected_form_runtime(
                organization=organization,
                application_id=application_id,
                entity_id=entity_id,
                mode=request.query_params.get("mode"),
                view_id=_optional_uuid(request.query_params.get("viewId"), field="viewId"),
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(FormRuntimeSerializer({**payload, "requestId": _request_id(request)}).data)


class PublishedFormSelectionView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = PublishedFormSelectionSerializer

    @extend_schema(responses={200: PublishedFormSelectionSerializer})
    def get(
        self,
        request: Request,
        organization_id: UUID,
        entity_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, _membership, _decision = require_record_action(
            actor=actor,
            organization_id=organization_id,
            action="record.read",
            entity_id=entity_id,
        )
        try:
            entity, selection = get_published_form_selection(
                organization=organization,
                entity_id=entity_id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            PublishedFormSelectionSerializer(
                {
                    "entityId": entity.id,
                    "applicationId": entity.application_id,
                    "selection": selection,
                    "requestId": _request_id(request),
                }
            ).data
        )


class PublishedFormRuntimeView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = FormRuntimeSerializer

    @extend_schema(
        responses={200: FormRuntimeSerializer},
        parameters=[MODE_QUERY, RECORD_QUERY],
    )
    def get(
        self,
        request: Request,
        organization_id: UUID,
        entity_id: UUID,
        form_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        mode = request.query_params.get("mode")
        record_id = _optional_uuid(request.query_params.get("recordId"), field="recordId")
        if mode == "create":
            organization, membership, _decision = require_record_action(
                actor=actor,
                organization_id=organization_id,
                action="record.create",
                entity_id=entity_id,
            )
            read_decision = None
        elif mode == "edit":
            organization, membership, _update = require_record_action(
                actor=actor,
                organization_id=organization_id,
                action="record.update",
                entity_id=entity_id,
                record_id=record_id,
            )
            _organization, membership, read_decision = require_record_action(
                actor=actor,
                organization_id=organization_id,
                action="record.read",
                entity_id=entity_id,
                record_id=record_id,
            )
        else:
            organization, membership, read_decision = require_record_action(
                actor=actor,
                organization_id=organization_id,
                action="record.read",
                entity_id=entity_id,
                record_id=record_id,
            )
        try:
            payload = get_published_form_runtime(
                organization=organization,
                membership=membership,
                actor=actor,
                entity_id=entity_id,
                form_id=form_id,
                mode=mode,
                record_id=record_id,
                read_decision=read_decision,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(FormRuntimeSerializer({**payload, "requestId": _request_id(request)}).data)


class PublishedSelectedFormRuntimeView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = FormRuntimeSerializer

    @extend_schema(
        responses={200: FormRuntimeSerializer},
        parameters=[MODE_QUERY, RECORD_QUERY, VIEW_QUERY],
    )
    def get(
        self,
        request: Request,
        organization_id: UUID,
        entity_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        mode = request.query_params.get("mode")
        record_id = _optional_uuid(request.query_params.get("recordId"), field="recordId")
        if mode == "create":
            organization, membership, _decision = require_record_action(
                actor=actor,
                organization_id=organization_id,
                action="record.create",
                entity_id=entity_id,
            )
            read_decision = None
        elif mode == "edit":
            organization, membership, _update = require_record_action(
                actor=actor,
                organization_id=organization_id,
                action="record.update",
                entity_id=entity_id,
                record_id=record_id,
            )
            _organization, membership, read_decision = require_record_action(
                actor=actor,
                organization_id=organization_id,
                action="record.read",
                entity_id=entity_id,
                record_id=record_id,
            )
        else:
            organization, membership, read_decision = require_record_action(
                actor=actor,
                organization_id=organization_id,
                action="record.read",
                entity_id=entity_id,
                record_id=record_id,
            )
        try:
            payload = get_published_selected_form_runtime(
                organization=organization,
                membership=membership,
                actor=actor,
                entity_id=entity_id,
                mode=mode,
                record_id=record_id,
                read_decision=read_decision,
                view_id=_optional_uuid(request.query_params.get("viewId"), field="viewId"),
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(FormRuntimeSerializer({**payload, "requestId": _request_id(request)}).data)
