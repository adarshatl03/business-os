from __future__ import annotations

from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import NotAuthenticated, NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from identity.authentication import SessionAuthenticationWithChallenge
from identity.models import User
from identity.reauth import SAFE_REAUTH_FAILURE, ReauthenticationFailed, reauthenticate
from policy.models import SupportGrant
from policy.serializers import (
    SupportGrantApproveSerializer,
    SupportGrantListSerializer,
    SupportGrantRequestSerializer,
    SupportGrantResponseSerializer,
    SupportViewSerializer,
)
from policy.support import (
    approve_support_grant,
    list_support_grants,
    read_support_members,
    request_support_grant,
    revoke_support_grant,
)
from tenancy.access import get_operator_organization, require_authorized


def _require_actor(request: Request) -> User:
    actor = request.user
    if not isinstance(actor, User) or not actor.is_authenticated:
        raise NotAuthenticated("Authentication required.")
    return actor


def _request_id(request: Request) -> str:
    return getattr(request, "request_id", "")


def _grant_payload(grant: SupportGrant) -> dict:
    return {
        "id": grant.id,
        "operatorId": grant.operator_id,
        "reason": grant.reason,
        "scope": grant.scope,
        "status": grant.status,
        "durationMinutes": grant.duration_minutes,
        "expiresAt": grant.expires_at,
    }


def _raise_validation(exc: DjangoValidationError) -> None:
    if hasattr(exc, "message_dict"):
        raise ValidationError(exc.message_dict) from exc
    raise ValidationError({"non_field_errors": exc.messages}) from exc


class OperatorSupportGrantCollectionView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = SupportGrantRequestSerializer

    @extend_schema(responses={200: SupportGrantListSerializer})
    def get(self, request: Request, organization_id) -> Response:  # type: ignore[no-untyped-def]
        actor = _require_actor(request)
        organization = get_operator_organization(actor=actor, organization_id=organization_id)
        grants = [
            grant
            for grant in list_support_grants(organization=organization)
            if grant.operator_id == actor.id
        ]
        return Response(
            SupportGrantListSerializer(
                {
                    "grants": [_grant_payload(grant) for grant in grants],
                    "requestId": _request_id(request),
                }
            ).data
        )

    @method_decorator(csrf_protect)
    @extend_schema(
        request=SupportGrantRequestSerializer,
        responses={201: SupportGrantResponseSerializer},
    )
    def post(self, request: Request, organization_id) -> Response:  # type: ignore[no-untyped-def]
        actor = _require_actor(request)
        organization = get_operator_organization(actor=actor, organization_id=organization_id)
        serializer = SupportGrantRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            reauthenticate(
                actor=actor,
                password=serializer.validated_data["password"],
                totp_code=serializer.validated_data.get("totpCode") or None,
            )
            grant = request_support_grant(
                actor=actor,
                organization=organization,
                reason=serializer.validated_data["reason"],
                scope=serializer.validated_data["scope"],
                duration_minutes=serializer.validated_data["durationMinutes"],
            )
        except ReauthenticationFailed as exc:
            raise ValidationError({"password": [str(exc) or SAFE_REAUTH_FAILURE]}) from exc
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            SupportGrantResponseSerializer(
                {"grant": _grant_payload(grant), "requestId": _request_id(request)}
            ).data,
            status=201,
        )


class OperatorSupportView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = SupportViewSerializer

    @extend_schema(responses={200: SupportViewSerializer})
    def get(self, request: Request, organization_id) -> Response:  # type: ignore[no-untyped-def]
        actor = _require_actor(request)
        organization = get_operator_organization(actor=actor, organization_id=organization_id)
        grant, members = read_support_members(actor=actor, organization=organization)
        return Response(
            SupportViewSerializer(
                {
                    "organizationId": organization.id,
                    "grantId": grant.id,
                    "scope": grant.scope,
                    "members": [
                        {
                            "id": membership.id,
                            "email": membership.user.email,
                            "role": membership.role,
                            "status": membership.status,
                        }
                        for membership in members
                    ],
                    "requestId": _request_id(request),
                }
            ).data
        )


class OwnerSupportGrantCollectionView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = SupportGrantListSerializer

    @extend_schema(responses={200: SupportGrantListSerializer})
    def get(self, request: Request, organization_id) -> Response:  # type: ignore[no-untyped-def]
        actor = _require_actor(request)
        organization, _membership = require_authorized(
            actor=actor,
            organization_id=organization_id,
            action="support.grant.approve",
        )
        grants = list_support_grants(organization=organization)
        return Response(
            SupportGrantListSerializer(
                {
                    "grants": [_grant_payload(grant) for grant in grants],
                    "requestId": _request_id(request),
                }
            ).data
        )


class OwnerSupportGrantApproveView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = SupportGrantApproveSerializer

    @method_decorator(csrf_protect)
    @extend_schema(
        request=SupportGrantApproveSerializer,
        responses={200: SupportGrantResponseSerializer},
    )
    def post(self, request: Request, organization_id, grant_id) -> Response:  # type: ignore[no-untyped-def]
        actor = _require_actor(request)
        organization, _membership = require_authorized(
            actor=actor,
            organization_id=organization_id,
            action="support.grant.approve",
        )
        serializer = SupportGrantApproveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            reauthenticate(
                actor=actor,
                password=serializer.validated_data["password"],
                totp_code=serializer.validated_data.get("totpCode") or None,
            )
            grant = approve_support_grant(
                actor=actor,
                organization=organization,
                grant_id=grant_id,
            )
        except ReauthenticationFailed as exc:
            raise ValidationError({"password": [str(exc) or SAFE_REAUTH_FAILURE]}) from exc
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            SupportGrantResponseSerializer(
                {"grant": _grant_payload(grant), "requestId": _request_id(request)}
            ).data
        )


class SupportGrantRevokeView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = SupportGrantApproveSerializer

    @method_decorator(csrf_protect)
    @extend_schema(
        request=SupportGrantApproveSerializer,
        responses={200: SupportGrantResponseSerializer},
    )
    def post(self, request: Request, organization_id, grant_id) -> Response:  # type: ignore[no-untyped-def]
        actor = _require_actor(request)
        owner_authorized = False
        try:
            organization, _membership = require_authorized(
                actor=actor,
                organization_id=organization_id,
                action="support.grant.approve",
            )
            owner_authorized = True
        except PermissionDenied, NotFound:
            if not (actor.is_privileged and actor.mfa_enabled):
                raise
            organization = get_operator_organization(actor=actor, organization_id=organization_id)
        serializer = SupportGrantApproveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        grant = SupportGrant.objects.filter(organization=organization, pk=grant_id).first()
        if grant is None or (not owner_authorized and grant.operator_id != actor.id):
            raise ValidationError({"grant": "Support grant not found."})
        try:
            reauthenticate(
                actor=actor,
                password=serializer.validated_data["password"],
                totp_code=serializer.validated_data.get("totpCode") or None,
            )
            grant = revoke_support_grant(
                actor=actor,
                organization=organization,
                grant_id=grant_id,
            )
        except ReauthenticationFailed as exc:
            raise ValidationError({"password": [str(exc) or SAFE_REAUTH_FAILURE]}) from exc
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            SupportGrantResponseSerializer(
                {"grant": _grant_payload(grant), "requestId": _request_id(request)}
            ).data
        )
