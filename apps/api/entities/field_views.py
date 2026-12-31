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

from entities.choice_fields import is_choice_family
from entities.field_dependencies import scan_field_dependencies
from entities.field_serializers import (
    EntityFieldArchiveSerializer,
    EntityFieldCreateSerializer,
    EntityFieldListSerializer,
    EntityFieldReorderSerializer,
    EntityFieldResponseSerializer,
    EntityFieldUpdateSerializer,
    FieldDependenciesSerializer,
    FieldOptionArchiveSerializer,
    FieldOptionCreateSerializer,
    FieldOptionListSerializer,
    FieldOptionReorderSerializer,
    FieldOptionResponseSerializer,
    FieldOptionUpdateSerializer,
)
from entities.field_services import (
    archive_entity_field,
    archive_field_option,
    create_entity_field,
    create_field_option,
    get_entity_field,
    list_entity_fields,
    list_field_options,
    reorder_entity_fields,
    reorder_field_options,
    update_entity_field,
    update_field_option,
)
from entities.models import EntityField, EntityFieldOption
from identity.authentication import SessionAuthenticationWithChallenge
from identity.models import User
from tenancy.access import require_authorized
from tenancy.lifecycle import require_organization_action

_CAMEL_KEYS = {
    "field_type": "fieldType",
    "default_value": "defaultValue",
    "read_only": "readOnly",
    "sort_order": "sortOrder",
}


def _require_actor(request: Request) -> User:
    actor = request.user
    if not isinstance(actor, User) or not actor.is_authenticated:
        raise NotAuthenticated("Authentication required.")
    return actor


def _request_id(request: Request) -> str:
    return getattr(request, "request_id", "")


def _option_payload(option: EntityFieldOption) -> dict:
    return {
        "id": option.id,
        "fieldId": option.field_id,
        "label": option.label,
        "sortOrder": option.sort_order,
        "status": option.status,
    }


def _field_payload(field: EntityField) -> dict:
    options = []
    if is_choice_family(field.field_type):
        options = [_option_payload(option) for option in field.options.order_by("sort_order", "id")]
    return {
        "id": field.id,
        "organizationId": field.organization_id,
        "entityId": field.entity_id,
        "alias": field.alias,
        "label": field.label,
        "description": field.description,
        "fieldType": field.field_type,
        "required": field.required,
        "unique": field.unique,
        "readOnly": field.read_only,
        "searchable": field.searchable,
        "indexed": field.indexed,
        "defaultValue": field.default_value,
        "validation": field.validation,
        "configuration": field.configuration,
        "status": field.status,
        "sortOrder": field.sort_order,
        "options": options,
    }


def _camelize(message_dict: dict) -> dict:
    converted = {}
    for key, value in message_dict.items():
        converted[_CAMEL_KEYS.get(key, key)] = value
    return converted


def _raise_validation(exc: DjangoValidationError) -> None:
    message_dict = getattr(exc, "message_dict", {})
    if "application" in message_dict:
        raise NotFound("Application not found.") from exc
    if "entity" in message_dict:
        raise NotFound("Entity not found.") from exc
    if "field" in message_dict and message_dict.get("field") == ["Field not found."]:
        raise NotFound("Field not found.") from exc
    if "option" in message_dict and message_dict.get("option") == ["Option not found."]:
        raise NotFound("Option not found.") from exc
    if hasattr(exc, "message_dict"):
        raise ValidationError(_camelize(exc.message_dict)) from exc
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


def _field_response(*, application, entity, field, request: Request) -> dict:
    return {
        "applicationId": application.id,
        "entityId": entity.id,
        "draftRevision": application.draft_revision,
        "entityDraftRevision": entity.draft_revision,
        "field": _field_payload(field),
        "requestId": _request_id(request),
    }


class EntityFieldCollectionView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = EntityFieldCreateSerializer

    @extend_schema(responses={200: EntityFieldListSerializer})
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
            application, entity, fields, archived = list_entity_fields(
                organization=organization,
                application_id=application_id,
                entity_id=entity_id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            EntityFieldListSerializer(
                {
                    "applicationId": application.id,
                    "entityId": entity.id,
                    "draftRevision": application.draft_revision,
                    "entityDraftRevision": entity.draft_revision,
                    "fields": [_field_payload(field) for field in fields],
                    "archivedFields": [_field_payload(field) for field in archived],
                    "requestId": _request_id(request),
                }
            ).data
        )

    @method_decorator(csrf_protect)
    @extend_schema(
        request=EntityFieldCreateSerializer,
        responses={201: EntityFieldResponseSerializer},
    )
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
        serializer = EntityFieldCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            application, entity, field = create_entity_field(
                actor=actor,
                organization=organization,
                application_id=application_id,
                entity_id=entity_id,
                expected_draft_revision=data["expectedDraftRevision"],
                label=data["label"],
                field_type=data["fieldType"],
                alias=data.get("alias"),
                description=data.get("description", ""),
                required=data.get("required", False),
                unique=data.get("unique", False),
                read_only=data.get("readOnly", False),
                searchable=data.get("searchable", False),
                indexed=data.get("indexed", False),
                default_value=data.get("defaultValue"),
                validation=data.get("validation"),
                configuration=data.get("configuration"),
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            EntityFieldResponseSerializer(
                _field_response(
                    application=application,
                    entity=entity,
                    field=field,
                    request=request,
                )
            ).data,
            status=201,
        )


class EntityFieldReorderView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = EntityFieldReorderSerializer

    @method_decorator(csrf_protect)
    @extend_schema(
        request=EntityFieldReorderSerializer,
        responses={200: EntityFieldListSerializer},
    )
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
        serializer = EntityFieldReorderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            application, entity, fields = reorder_entity_fields(
                actor=actor,
                organization=organization,
                application_id=application_id,
                entity_id=entity_id,
                expected_draft_revision=serializer.validated_data["expectedDraftRevision"],
                field_ids=list(serializer.validated_data["fieldIds"]),
            )
            _application, _entity, _fields, archived = list_entity_fields(
                organization=organization,
                application_id=application_id,
                entity_id=entity_id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            EntityFieldListSerializer(
                {
                    "applicationId": application.id,
                    "entityId": entity.id,
                    "draftRevision": application.draft_revision,
                    "entityDraftRevision": entity.draft_revision,
                    "fields": [_field_payload(field) for field in fields],
                    "archivedFields": [_field_payload(field) for field in archived],
                    "requestId": _request_id(request),
                }
            ).data
        )


class EntityFieldDetailView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = EntityFieldUpdateSerializer

    @extend_schema(responses={200: EntityFieldResponseSerializer})
    def get(
        self,
        request: Request,
        organization_id: UUID,
        application_id: UUID,
        entity_id: UUID,
        field_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=False,
        )
        try:
            application, entity, field = get_entity_field(
                organization=organization,
                application_id=application_id,
                entity_id=entity_id,
                field_id=field_id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            EntityFieldResponseSerializer(
                _field_response(
                    application=application,
                    entity=entity,
                    field=field,
                    request=request,
                )
            ).data
        )

    @method_decorator(csrf_protect)
    @extend_schema(
        request=EntityFieldUpdateSerializer,
        responses={200: EntityFieldResponseSerializer},
    )
    def patch(
        self,
        request: Request,
        organization_id: UUID,
        application_id: UUID,
        entity_id: UUID,
        field_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=True,
        )
        serializer = EntityFieldUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        updates = {}
        mapping = {
            "label": "label",
            "description": "description",
            "required": "required",
            "unique": "unique",
            "readOnly": "read_only",
            "searchable": "searchable",
            "indexed": "indexed",
            "defaultValue": "default_value",
            "validation": "validation",
            "configuration": "configuration",
            "status": "status",
        }
        for source, target in mapping.items():
            if source in data:
                updates[target] = data[source]
        try:
            application, entity, field = update_entity_field(
                actor=actor,
                organization=organization,
                application_id=application_id,
                entity_id=entity_id,
                field_id=field_id,
                expected_draft_revision=data["expectedDraftRevision"],
                updates=updates,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            EntityFieldResponseSerializer(
                _field_response(
                    application=application,
                    entity=entity,
                    field=field,
                    request=request,
                )
            ).data
        )

    @method_decorator(csrf_protect)
    @extend_schema(
        request=EntityFieldArchiveSerializer,
        responses={200: EntityFieldResponseSerializer},
    )
    def delete(
        self,
        request: Request,
        organization_id: UUID,
        application_id: UUID,
        entity_id: UUID,
        field_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=True,
        )
        serializer = EntityFieldArchiveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            application, entity, field = archive_entity_field(
                actor=actor,
                organization=organization,
                application_id=application_id,
                entity_id=entity_id,
                field_id=field_id,
                expected_draft_revision=serializer.validated_data["expectedDraftRevision"],
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            EntityFieldResponseSerializer(
                _field_response(
                    application=application,
                    entity=entity,
                    field=field,
                    request=request,
                )
            ).data
        )


class FieldOptionCollectionView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = FieldOptionCreateSerializer

    @extend_schema(responses={200: FieldOptionListSerializer})
    def get(
        self,
        request: Request,
        organization_id: UUID,
        application_id: UUID,
        entity_id: UUID,
        field_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=False,
        )
        try:
            application, entity, field, options = list_field_options(
                organization=organization,
                application_id=application_id,
                entity_id=entity_id,
                field_id=field_id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            FieldOptionListSerializer(
                {
                    "applicationId": application.id,
                    "entityId": entity.id,
                    "fieldId": field.id,
                    "draftRevision": application.draft_revision,
                    "entityDraftRevision": entity.draft_revision,
                    "options": [_option_payload(option) for option in options],
                    "requestId": _request_id(request),
                }
            ).data
        )

    @method_decorator(csrf_protect)
    @extend_schema(
        request=FieldOptionCreateSerializer,
        responses={201: FieldOptionResponseSerializer},
    )
    def post(
        self,
        request: Request,
        organization_id: UUID,
        application_id: UUID,
        entity_id: UUID,
        field_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=True,
        )
        serializer = FieldOptionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            application, entity, field, option = create_field_option(
                actor=actor,
                organization=organization,
                application_id=application_id,
                entity_id=entity_id,
                field_id=field_id,
                expected_draft_revision=serializer.validated_data["expectedDraftRevision"],
                label=serializer.validated_data["label"],
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            FieldOptionResponseSerializer(
                {
                    "applicationId": application.id,
                    "entityId": entity.id,
                    "fieldId": field.id,
                    "draftRevision": application.draft_revision,
                    "entityDraftRevision": entity.draft_revision,
                    "option": _option_payload(option),
                    "requestId": _request_id(request),
                }
            ).data,
            status=201,
        )


class FieldOptionReorderView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = FieldOptionReorderSerializer

    @method_decorator(csrf_protect)
    @extend_schema(
        request=FieldOptionReorderSerializer,
        responses={200: FieldOptionListSerializer},
    )
    def post(
        self,
        request: Request,
        organization_id: UUID,
        application_id: UUID,
        entity_id: UUID,
        field_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=True,
        )
        serializer = FieldOptionReorderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            application, entity, field, options = reorder_field_options(
                actor=actor,
                organization=organization,
                application_id=application_id,
                entity_id=entity_id,
                field_id=field_id,
                expected_draft_revision=serializer.validated_data["expectedDraftRevision"],
                option_ids=list(serializer.validated_data["optionIds"]),
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        active = [option for option in options if option.status == EntityFieldOption.Status.ACTIVE]
        return Response(
            FieldOptionListSerializer(
                {
                    "applicationId": application.id,
                    "entityId": entity.id,
                    "fieldId": field.id,
                    "draftRevision": application.draft_revision,
                    "entityDraftRevision": entity.draft_revision,
                    "options": [_option_payload(option) for option in active],
                    "requestId": _request_id(request),
                }
            ).data
        )


class FieldOptionDetailView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = FieldOptionUpdateSerializer

    @method_decorator(csrf_protect)
    @extend_schema(
        request=FieldOptionUpdateSerializer,
        responses={200: FieldOptionResponseSerializer},
    )
    def patch(
        self,
        request: Request,
        organization_id: UUID,
        application_id: UUID,
        entity_id: UUID,
        field_id: UUID,
        option_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=True,
        )
        serializer = FieldOptionUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            application, entity, field, option = update_field_option(
                actor=actor,
                organization=organization,
                application_id=application_id,
                entity_id=entity_id,
                field_id=field_id,
                option_id=option_id,
                expected_draft_revision=serializer.validated_data["expectedDraftRevision"],
                label=serializer.validated_data["label"],
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            FieldOptionResponseSerializer(
                {
                    "applicationId": application.id,
                    "entityId": entity.id,
                    "fieldId": field.id,
                    "draftRevision": application.draft_revision,
                    "entityDraftRevision": entity.draft_revision,
                    "option": _option_payload(option),
                    "requestId": _request_id(request),
                }
            ).data
        )

    @method_decorator(csrf_protect)
    @extend_schema(
        request=FieldOptionArchiveSerializer,
        responses={200: FieldOptionResponseSerializer},
    )
    def delete(
        self,
        request: Request,
        organization_id: UUID,
        application_id: UUID,
        entity_id: UUID,
        field_id: UUID,
        option_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=True,
        )
        serializer = FieldOptionArchiveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            application, entity, field, option = archive_field_option(
                actor=actor,
                organization=organization,
                application_id=application_id,
                entity_id=entity_id,
                field_id=field_id,
                option_id=option_id,
                expected_draft_revision=serializer.validated_data["expectedDraftRevision"],
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            FieldOptionResponseSerializer(
                {
                    "applicationId": application.id,
                    "entityId": entity.id,
                    "fieldId": field.id,
                    "draftRevision": application.draft_revision,
                    "entityDraftRevision": entity.draft_revision,
                    "option": _option_payload(option),
                    "requestId": _request_id(request),
                }
            ).data
        )


class EntityFieldDependenciesView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = FieldDependenciesSerializer

    @extend_schema(responses={200: FieldDependenciesSerializer})
    def get(
        self,
        request: Request,
        organization_id: UUID,
        application_id: UUID,
        entity_id: UUID,
        field_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, _membership = _require_application_access(
            actor=actor,
            organization_id=organization_id,
            write=False,
        )
        try:
            application, entity, field = get_entity_field(
                organization=organization,
                application_id=application_id,
                entity_id=entity_id,
                field_id=field_id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        dependencies = scan_field_dependencies(
            organization=organization,
            entity=entity,
            field=field,
        )
        return Response(
            FieldDependenciesSerializer(
                {
                    "applicationId": application.id,
                    "entityId": entity.id,
                    "fieldId": field.id,
                    "referenced": dependencies["referenced"],
                    "canArchive": dependencies["canArchive"],
                    "rules": dependencies["rules"],
                    "permissions": dependencies["permissions"],
                    "lookupLinks": dependencies["lookupLinks"],
                    "savedFilters": dependencies["savedFilters"],
                    "forms": dependencies["forms"],
                    "views": dependencies["views"],
                    "workflows": dependencies["workflows"],
                    "templates": dependencies["templates"],
                    "requestId": _request_id(request),
                }
            ).data
        )
