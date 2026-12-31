from __future__ import annotations

from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import NotAuthenticated, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from identity.authentication import SessionAuthenticationWithChallenge
from identity.models import User
from policy.assignments import (
    assign_membership_policy_role,
    list_membership_roles,
    list_roles,
    revoke_membership_policy_role,
)
from policy.models import Role
from policy.serializers import (
    MembershipRoleAssignSerializer,
    MembershipRoleListSerializer,
    RoleListSerializer,
)
from tenancy.access import require_authorized


def _require_actor(request: Request) -> User:
    actor = request.user
    if not isinstance(actor, User) or not actor.is_authenticated:
        raise NotAuthenticated("Authentication required.")
    return actor


def _request_id(request: Request) -> str:
    return getattr(request, "request_id", "")


def _role_payload(role: Role) -> dict:
    return {
        "id": role.id,
        "key": role.key,
        "name": role.name,
        "isSystem": role.is_system,
    }


def _raise_validation(exc: DjangoValidationError) -> None:
    if hasattr(exc, "message_dict"):
        raise ValidationError(exc.message_dict) from exc
    raise ValidationError({"non_field_errors": exc.messages}) from exc


class RoleCollectionView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = RoleListSerializer

    @extend_schema(responses={200: RoleListSerializer})
    def get(self, request: Request, organization_id) -> Response:  # type: ignore[no-untyped-def]
        actor = _require_actor(request)
        organization, _membership = require_authorized(
            actor=actor,
            organization_id=organization_id,
            action="organization.roles.manage",
        )
        return Response(
            RoleListSerializer(
                {
                    "roles": [
                        _role_payload(role) for role in list_roles(organization=organization)
                    ],
                    "requestId": _request_id(request),
                }
            ).data
        )


class MembershipRoleCollectionView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = MembershipRoleAssignSerializer

    @extend_schema(responses={200: MembershipRoleListSerializer})
    def get(self, request: Request, organization_id, membership_id) -> Response:  # type: ignore[no-untyped-def]
        actor = _require_actor(request)
        organization, _membership = require_authorized(
            actor=actor,
            organization_id=organization_id,
            action="organization.roles.manage",
        )
        try:
            membership, roles = list_membership_roles(
                organization=organization,
                membership_id=membership_id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            MembershipRoleListSerializer(
                {
                    "membershipId": membership.id,
                    "roles": [_role_payload(role) for role in roles],
                    "requestId": _request_id(request),
                }
            ).data
        )

    @method_decorator(csrf_protect)
    @extend_schema(
        request=MembershipRoleAssignSerializer,
        responses={200: MembershipRoleListSerializer},
    )
    def post(self, request: Request, organization_id, membership_id) -> Response:  # type: ignore[no-untyped-def]
        actor = _require_actor(request)
        organization, _membership = require_authorized(
            actor=actor,
            organization_id=organization_id,
            action="organization.roles.manage",
        )
        serializer = MembershipRoleAssignSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            membership, _role = assign_membership_policy_role(
                actor=actor,
                organization=organization,
                membership_id=membership_id,
                role_key=serializer.validated_data["roleKey"],
            )
            membership, roles = list_membership_roles(
                organization=organization,
                membership_id=membership.id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            MembershipRoleListSerializer(
                {
                    "membershipId": membership.id,
                    "roles": [_role_payload(role) for role in roles],
                    "requestId": _request_id(request),
                }
            ).data
        )


class MembershipRoleDetailView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = MembershipRoleListSerializer

    @method_decorator(csrf_protect)
    @extend_schema(responses={200: MembershipRoleListSerializer})
    def delete(self, request: Request, organization_id, membership_id, role_key) -> Response:  # type: ignore[no-untyped-def]
        actor = _require_actor(request)
        organization, _membership = require_authorized(
            actor=actor,
            organization_id=organization_id,
            action="organization.roles.manage",
        )
        try:
            membership, _role = revoke_membership_policy_role(
                actor=actor,
                organization=organization,
                membership_id=membership_id,
                role_key=role_key,
            )
            membership, roles = list_membership_roles(
                organization=organization,
                membership_id=membership.id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        return Response(
            MembershipRoleListSerializer(
                {
                    "membershipId": membership.id,
                    "roles": [_role_payload(role) for role in roles],
                    "requestId": _request_id(request),
                }
            ).data
        )
