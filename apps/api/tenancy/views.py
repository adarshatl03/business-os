from __future__ import annotations

from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework.exceptions import NotAuthenticated, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from identity.authentication import SessionAuthenticationWithChallenge
from identity.email import normalize_email
from identity.reauth import SAFE_REAUTH_FAILURE, ReauthenticationFailed, reauthenticate
from identity.throttle import RateLimitExceeded
from records.organization_export import build_organization_data_export
from tenancy.access import (
    get_operator_organization,
    get_visible_organization,
    require_owner,
    require_owner_action,
)
from tenancy.context import (
    TenantContextInvalid,
    resolve_active_organization,
    set_active_organization,
)
from tenancy.db_context import set_db_tenant_id
from tenancy.serializers import (
    CurrentOrganizationSerializer,
    DeletionRequestResponseSerializer,
    DeletionRequestSerializer,
    InvitationAcceptSerializer,
    InvitationCreateSerializer,
    InvitationListSerializer,
    InvitationResponseSerializer,
    InvitationSerializer,
    MemberListSerializer,
    MemberResponseSerializer,
    MemberRoleSerializer,
    MemberSerializer,
    MembershipResponseSerializer,
    MembershipSerializer,
    OrganizationCreateSerializer,
    OrganizationExportSerializer,
    OrganizationLifecycleSerializer,
    OrganizationListSerializer,
    OrganizationResponseSerializer,
    OrganizationSerializer,
    OrganizationUpdateSerializer,
    TransferOwnerResponseSerializer,
    TransferOwnerSerializer,
)
from tenancy.services import (
    SAFE_INVITE_FAILURE,
    InvitationFailed,
    accept_invitation,
    assign_membership_role,
    build_organization_export,
    close_organization,
    create_deletion_request,
    issue_invitation,
    list_actor_organizations,
    list_organization_members,
    list_pending_invitations,
    mark_organization_deleted,
    pending_deletion_request,
    provision_organization,
    record_metadata_export,
    reopen_organization,
    revoke_invitation,
    revoke_membership,
    suspend_organization,
    transfer_ownership,
    unsuspend_organization,
    update_organization_settings,
)
from tenancy.throttle import throttle_invite, throttle_invite_accept, throttle_owner_transfer


def _request_id(request: Request) -> str:
    return getattr(request, "request_id", "")


def _organization_payload(organization) -> dict:  # type: ignore[no-untyped-def]
    return {
        "id": organization.id,
        "slug": organization.slug,
        "name": organization.name,
        "timezone": organization.timezone,
        "status": organization.status,
        "policyRevision": organization.policy_revision,
        "lastMetadataExportedAt": organization.last_metadata_exported_at,
        "pendingDeletionRequestId": (
            pending.id
            if (pending := pending_deletion_request(organization=organization)) is not None
            else None
        ),
    }


def _listed_organization_payloads(organizations) -> list[dict]:  # type: ignore[no-untyped-def]
    payloads = []
    for organization in organizations:
        set_db_tenant_id(organization.id)
        payloads.append(_organization_payload(organization))
    set_db_tenant_id(None)
    return payloads


def _workspace_payload(workspace) -> dict:  # type: ignore[no-untyped-def]
    return {
        "id": workspace.id,
        "name": workspace.name,
        "isDefault": workspace.is_default,
    }


def _require_actor(request: Request):  # type: ignore[no-untyped-def]
    user = request.user
    if not user.is_authenticated or not user.is_active:
        raise NotAuthenticated("Authentication required.")
    return user


class OrganizationCollectionView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = OrganizationCreateSerializer

    @extend_schema(responses={200: OrganizationListSerializer})
    def get(self, request: Request) -> Response:
        actor = _require_actor(request)
        organizations = list_actor_organizations(actor=actor)
        return Response(
            OrganizationListSerializer(
                {
                    "organizations": _listed_organization_payloads(organizations),
                    "requestId": _request_id(request),
                }
            ).data
        )

    @method_decorator(csrf_protect)
    @extend_schema(
        request=OrganizationCreateSerializer,
        responses={
            201: OrganizationResponseSerializer,
            409: OpenApiResponse(description="Slug already exists"),
        },
    )
    def post(self, request: Request) -> Response:
        actor = _require_actor(request)
        serializer = OrganizationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            organization = provision_organization(
                actor=actor,
                name=serializer.validated_data["name"],
                slug=serializer.validated_data["slug"],
                timezone=serializer.validated_data.get("timezone") or "UTC",
            )
        except DjangoValidationError as exc:
            if hasattr(exc, "message_dict"):
                raise ValidationError(exc.message_dict) from exc
            raise ValidationError({"non_field_errors": exc.messages}) from exc
        return Response(
            OrganizationResponseSerializer(
                {
                    "organization": OrganizationSerializer(
                        _organization_payload(organization)
                    ).data,
                    "requestId": _request_id(request),
                }
            ).data,
            status=201,
        )


def _client_ip(request: Request) -> str:
    return request.META.get("REMOTE_ADDR") or "unknown"


def _rate_limited(exc: RateLimitExceeded, request: Request) -> Response:
    response = Response(
        {
            "error": {
                "code": "RATE_LIMITED",
                "message": "Too many requests. Try again later.",
                "requestId": _request_id(request),
            }
        },
        status=429,
    )
    response["Retry-After"] = str(exc.retry_after)
    return response


def _invitation_payload(invitation) -> dict:  # type: ignore[no-untyped-def]
    return {
        "id": invitation.id,
        "email": invitation.email,
        "role": invitation.role,
        "status": invitation.status,
        "expiresAt": invitation.expires_at,
    }


class InvitationCollectionView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = InvitationCreateSerializer

    @extend_schema(responses={200: InvitationListSerializer})
    def get(self, request: Request, organization_id) -> Response:  # type: ignore[no-untyped-def]
        actor = _require_actor(request)
        organization, _membership = require_owner(
            actor=actor,
            organization_id=organization_id,
        )
        invitations = list_pending_invitations(organization=organization)
        return Response(
            InvitationListSerializer(
                {
                    "invitations": [_invitation_payload(invitation) for invitation in invitations],
                    "requestId": _request_id(request),
                }
            ).data
        )

    @method_decorator(csrf_protect)
    @extend_schema(
        request=InvitationCreateSerializer,
        responses={201: InvitationResponseSerializer},
    )
    def post(self, request: Request, organization_id) -> Response:  # type: ignore[no-untyped-def]
        actor = _require_actor(request)
        organization, _membership = require_owner_action(
            actor=actor, organization_id=organization_id, action="invite"
        )
        serializer = InvitationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            email = normalize_email(serializer.validated_data["email"])
            throttle_invite(
                organization_id=str(organization.id),
                email=email,
                ip_address=_client_ip(request),
            )
            invitation = issue_invitation(
                actor=actor,
                organization=organization,
                email=email,
                role=serializer.validated_data.get("role") or "member",
            )
        except RateLimitExceeded as exc:
            return _rate_limited(exc, request)
        except DjangoValidationError as exc:
            if hasattr(exc, "message_dict"):
                raise ValidationError(exc.message_dict) from exc
            raise ValidationError({"non_field_errors": exc.messages}) from exc
        return Response(
            InvitationResponseSerializer(
                {
                    "invitation": InvitationSerializer(_invitation_payload(invitation)).data,
                    "requestId": _request_id(request),
                }
            ).data,
            status=201,
        )


class InvitationRevokeView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = InvitationResponseSerializer

    @method_decorator(csrf_protect)
    @extend_schema(responses={200: InvitationResponseSerializer})
    def post(self, request: Request, organization_id, invitation_id) -> Response:  # type: ignore[no-untyped-def]
        actor = _require_actor(request)
        organization, _membership = require_owner_action(
            actor=actor, organization_id=organization_id, action="invite"
        )
        try:
            invitation = revoke_invitation(
                organization=organization,
                invitation_id=invitation_id,
                actor=actor,
            )
        except InvitationFailed as exc:
            raise ValidationError({"invitation": [str(exc) or SAFE_INVITE_FAILURE]}) from exc
        return Response(
            InvitationResponseSerializer(
                {
                    "invitation": InvitationSerializer(_invitation_payload(invitation)).data,
                    "requestId": _request_id(request),
                }
            ).data
        )


class InvitationAcceptView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = InvitationAcceptSerializer

    @method_decorator(csrf_protect)
    @extend_schema(
        request=InvitationAcceptSerializer,
        responses={200: MembershipResponseSerializer},
    )
    def post(self, request: Request, invitation_id) -> Response:  # type: ignore[no-untyped-def]
        actor = _require_actor(request)
        serializer = InvitationAcceptSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            throttle_invite_accept(ip_address=_client_ip(request))
            membership = accept_invitation(
                actor=actor,
                invitation_id=invitation_id,
                raw_token=serializer.validated_data["token"],
            )
        except RateLimitExceeded as exc:
            return _rate_limited(exc, request)
        except InvitationFailed as exc:
            raise ValidationError({"token": [str(exc) or SAFE_INVITE_FAILURE]}) from exc
        return Response(
            MembershipResponseSerializer(
                {
                    "membership": MembershipSerializer(
                        {
                            "id": membership.id,
                            "organizationId": membership.organization_id,
                            "role": membership.role,
                            "status": membership.status,
                        }
                    ).data,
                    "requestId": _request_id(request),
                }
            ).data
        )


def _membership_payload(membership) -> dict:  # type: ignore[no-untyped-def]
    return {
        "id": membership.id,
        "organizationId": membership.organization_id,
        "role": membership.role,
        "status": membership.status,
    }


class OrganizationSwitchView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = CurrentOrganizationSerializer

    @method_decorator(csrf_protect)
    @extend_schema(responses={200: CurrentOrganizationSerializer})
    def post(self, request: Request, organization_id) -> Response:  # type: ignore[no-untyped-def]
        actor = _require_actor(request)
        header_value = request.headers.get("X-Organization-Id")
        if header_value and str(organization_id) != header_value:
            raise TenantContextInvalid({"organizationId": "Organization selectors must match."})
        organization, membership = get_visible_organization(
            actor=actor,
            organization_id=organization_id,
        )
        set_active_organization(request, organization)
        return Response(
            CurrentOrganizationSerializer(
                {
                    "organization": _organization_payload(organization),
                    "membership": _membership_payload(membership),
                    "requestId": _request_id(request),
                }
            ).data
        )


class OrganizationCurrentView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = CurrentOrganizationSerializer

    @extend_schema(responses={200: CurrentOrganizationSerializer})
    def get(self, request: Request) -> Response:
        _require_actor(request)
        organization, membership = resolve_active_organization(request)
        return Response(
            CurrentOrganizationSerializer(
                {
                    "organization": _organization_payload(organization),
                    "membership": _membership_payload(membership),
                    "requestId": _request_id(request),
                }
            ).data
        )


def _member_payload(membership) -> dict:  # type: ignore[no-untyped-def]
    return {
        "id": membership.id,
        "email": membership.user.email,
        "role": membership.role,
        "status": membership.status,
    }


class OrganizationDetailView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = OrganizationResponseSerializer

    @extend_schema(responses={200: OrganizationResponseSerializer})
    def get(self, request: Request, organization_id) -> Response:  # type: ignore[no-untyped-def]
        actor = _require_actor(request)
        organization, _membership = get_visible_organization(
            actor=actor,
            organization_id=organization_id,
        )
        return Response(
            OrganizationResponseSerializer(
                {
                    "organization": _organization_payload(organization),
                    "requestId": _request_id(request),
                }
            ).data
        )

    @method_decorator(csrf_protect)
    @extend_schema(
        request=OrganizationUpdateSerializer,
        responses={200: OrganizationResponseSerializer},
    )
    def patch(self, request: Request, organization_id) -> Response:  # type: ignore[no-untyped-def]
        actor = _require_actor(request)
        organization, _membership = require_owner_action(
            actor=actor, organization_id=organization_id, action="settings"
        )
        serializer = OrganizationUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            organization = update_organization_settings(
                organization=organization,
                name=serializer.validated_data.get("name"),
                timezone=serializer.validated_data.get("timezone"),
                actor=actor,
            )
        except DjangoValidationError as exc:
            if hasattr(exc, "message_dict"):
                raise ValidationError(exc.message_dict) from exc
            raise ValidationError({"non_field_errors": exc.messages}) from exc
        return Response(
            OrganizationResponseSerializer(
                {
                    "organization": _organization_payload(organization),
                    "requestId": _request_id(request),
                }
            ).data
        )


class MemberCollectionView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = MemberListSerializer

    @extend_schema(responses={200: MemberListSerializer})
    def get(self, request: Request, organization_id) -> Response:  # type: ignore[no-untyped-def]
        actor = _require_actor(request)
        organization, _membership = get_visible_organization(
            actor=actor,
            organization_id=organization_id,
        )
        members = list_organization_members(organization=organization)
        return Response(
            MemberListSerializer(
                {
                    "members": [_member_payload(member) for member in members],
                    "requestId": _request_id(request),
                }
            ).data
        )


class MemberDetailView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = MemberRoleSerializer

    @method_decorator(csrf_protect)
    @extend_schema(request=MemberRoleSerializer, responses={200: MemberResponseSerializer})
    def patch(self, request: Request, organization_id, membership_id) -> Response:  # type: ignore[no-untyped-def]
        actor = _require_actor(request)
        organization, _membership = require_owner_action(
            actor=actor, organization_id=organization_id, action="members"
        )
        serializer = MemberRoleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            membership = assign_membership_role(
                organization=organization,
                membership_id=membership_id,
                role=serializer.validated_data["role"],
                actor=actor,
            )
        except DjangoValidationError as exc:
            if hasattr(exc, "message_dict"):
                raise ValidationError(exc.message_dict) from exc
            raise ValidationError({"non_field_errors": exc.messages}) from exc
        membership = type(membership).objects.select_related("user").get(pk=membership.pk)
        return Response(
            MemberResponseSerializer(
                {
                    "member": MemberSerializer(_member_payload(membership)).data,
                    "requestId": _request_id(request),
                }
            ).data
        )

    @method_decorator(csrf_protect)
    @extend_schema(responses={200: MemberResponseSerializer})
    def delete(self, request: Request, organization_id, membership_id) -> Response:  # type: ignore[no-untyped-def]
        actor = _require_actor(request)
        organization, _membership = require_owner_action(
            actor=actor, organization_id=organization_id, action="members"
        )
        try:
            membership = revoke_membership(
                organization=organization,
                membership_id=membership_id,
                actor=actor,
            )
        except DjangoValidationError as exc:
            if hasattr(exc, "message_dict"):
                raise ValidationError(exc.message_dict) from exc
            raise ValidationError({"non_field_errors": exc.messages}) from exc
        return Response(
            MemberResponseSerializer(
                {
                    "member": MemberSerializer(_member_payload(membership)).data,
                    "requestId": _request_id(request),
                }
            ).data
        )


class TransferOwnerView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = TransferOwnerSerializer

    @method_decorator(csrf_protect)
    @extend_schema(
        request=TransferOwnerSerializer,
        responses={200: TransferOwnerResponseSerializer},
    )
    def post(self, request: Request, organization_id) -> Response:  # type: ignore[no-untyped-def]
        actor = _require_actor(request)
        organization, _membership = require_owner_action(
            actor=actor, organization_id=organization_id, action="transfer"
        )
        serializer = TransferOwnerSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            throttle_owner_transfer(
                organization_id=str(organization.id),
                user_id=str(actor.pk),
                ip_address=_client_ip(request),
            )
            previous_owner, owner = transfer_ownership(
                actor=actor,
                organization=organization,
                membership_id=serializer.validated_data["membershipId"],
                password=serializer.validated_data["password"],
                totp_code=serializer.validated_data.get("totpCode") or None,
            )
        except RateLimitExceeded as exc:
            return _rate_limited(exc, request)
        except ReauthenticationFailed as exc:
            raise ValidationError({"password": [str(exc) or SAFE_REAUTH_FAILURE]}) from exc
        except DjangoValidationError as exc:
            if hasattr(exc, "message_dict"):
                raise ValidationError(exc.message_dict) from exc
            raise ValidationError({"non_field_errors": exc.messages}) from exc
        previous_owner = (
            type(previous_owner).objects.select_related("user").get(pk=previous_owner.pk)
        )
        owner = type(owner).objects.select_related("user").get(pk=owner.pk)
        return Response(
            TransferOwnerResponseSerializer(
                {
                    "previousOwner": MemberSerializer(_member_payload(previous_owner)).data,
                    "owner": MemberSerializer(_member_payload(owner)).data,
                    "requestId": _request_id(request),
                }
            ).data
        )


class OrganizationCloseView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = OrganizationLifecycleSerializer

    @method_decorator(csrf_protect)
    @extend_schema(
        request=OrganizationLifecycleSerializer,
        responses={200: OrganizationResponseSerializer},
    )
    def post(self, request: Request, organization_id) -> Response:  # type: ignore[no-untyped-def]
        actor = _require_actor(request)
        organization, _membership = require_owner_action(
            actor=actor, organization_id=organization_id, action="close"
        )
        serializer = OrganizationLifecycleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            throttle_owner_transfer(
                organization_id=str(organization.id),
                user_id=str(actor.pk),
                ip_address=_client_ip(request),
            )
            organization = close_organization(
                actor=actor,
                organization=organization,
                password=serializer.validated_data["password"],
                totp_code=serializer.validated_data.get("totpCode") or None,
            )
        except RateLimitExceeded as exc:
            return _rate_limited(exc, request)
        except ReauthenticationFailed as exc:
            raise ValidationError({"password": [str(exc) or SAFE_REAUTH_FAILURE]}) from exc
        except DjangoValidationError as exc:
            if hasattr(exc, "message_dict"):
                raise ValidationError(exc.message_dict) from exc
            raise ValidationError({"non_field_errors": exc.messages}) from exc
        return Response(
            OrganizationResponseSerializer(
                {
                    "organization": _organization_payload(organization),
                    "requestId": _request_id(request),
                }
            ).data
        )


class OrganizationExportView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = OrganizationExportSerializer

    @method_decorator(csrf_protect)
    @extend_schema(
        request=OrganizationLifecycleSerializer,
        responses={200: OrganizationExportSerializer},
    )
    def post(self, request: Request, organization_id) -> Response:  # type: ignore[no-untyped-def]
        actor = _require_actor(request)
        organization, membership = require_owner_action(
            actor=actor, organization_id=organization_id, action="export"
        )
        serializer = OrganizationLifecycleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            throttle_owner_transfer(
                organization_id=str(organization.id),
                user_id=str(actor.pk),
                ip_address=_client_ip(request),
            )
            reauthenticate(
                actor=actor,
                password=serializer.validated_data["password"],
                totp_code=serializer.validated_data.get("totpCode") or None,
            )
        except RateLimitExceeded as exc:
            return _rate_limited(exc, request)
        except ReauthenticationFailed as exc:
            raise ValidationError({"password": [str(exc) or SAFE_REAUTH_FAILURE]}) from exc
        organization = record_metadata_export(organization=organization, actor=actor)
        payload = build_organization_export(organization=organization)
        data_export = build_organization_data_export(
            organization=organization,
            actor=actor,
            membership=membership,
        )
        return Response(
            OrganizationExportSerializer(
                {
                    "organization": _organization_payload(payload["organization"]),
                    "workspaces": [
                        _workspace_payload(workspace) for workspace in payload["workspaces"]
                    ],
                    "members": [_member_payload(member) for member in payload["members"]],
                    "invitations": [
                        _invitation_payload(invitation) for invitation in payload["invitations"]
                    ],
                    **data_export,
                    "requestId": _request_id(request),
                }
            ).data
        )


class OrganizationDeletionRequestView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = OrganizationLifecycleSerializer

    @method_decorator(csrf_protect)
    @extend_schema(
        request=OrganizationLifecycleSerializer,
        responses={201: DeletionRequestResponseSerializer},
    )
    def post(self, request: Request, organization_id) -> Response:  # type: ignore[no-untyped-def]
        actor = _require_actor(request)
        organization, _membership = require_owner_action(
            actor=actor, organization_id=organization_id, action="request_deletion"
        )
        serializer = OrganizationLifecycleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            throttle_owner_transfer(
                organization_id=str(organization.id),
                user_id=str(actor.pk),
                ip_address=_client_ip(request),
            )
            deletion_request = create_deletion_request(
                actor=actor,
                organization=organization,
                password=serializer.validated_data["password"],
                totp_code=serializer.validated_data.get("totpCode") or None,
            )
        except RateLimitExceeded as exc:
            return _rate_limited(exc, request)
        except ReauthenticationFailed as exc:
            raise ValidationError({"password": [str(exc) or SAFE_REAUTH_FAILURE]}) from exc
        except DjangoValidationError as exc:
            if hasattr(exc, "message_dict"):
                raise ValidationError(exc.message_dict) from exc
            raise ValidationError({"non_field_errors": exc.messages}) from exc
        organization.refresh_from_db()
        return Response(
            DeletionRequestResponseSerializer(
                {
                    "deletionRequest": DeletionRequestSerializer(
                        {
                            "id": deletion_request.id,
                            "organizationId": deletion_request.organization_id,
                            "status": deletion_request.status,
                            "createdAt": deletion_request.created_at,
                        }
                    ).data,
                    "organization": _organization_payload(organization),
                    "requestId": _request_id(request),
                }
            ).data,
            status=201,
        )


class OrganizationReopenView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = OrganizationLifecycleSerializer

    @method_decorator(csrf_protect)
    @extend_schema(
        request=OrganizationLifecycleSerializer,
        responses={200: OrganizationResponseSerializer},
    )
    def post(self, request: Request, organization_id) -> Response:  # type: ignore[no-untyped-def]
        actor = _require_actor(request)
        organization, _membership = require_owner_action(
            actor=actor, organization_id=organization_id, action="reopen"
        )
        serializer = OrganizationLifecycleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            throttle_owner_transfer(
                organization_id=str(organization.id),
                user_id=str(actor.pk),
                ip_address=_client_ip(request),
            )
            organization = reopen_organization(
                actor=actor,
                organization=organization,
                password=serializer.validated_data["password"],
                totp_code=serializer.validated_data.get("totpCode") or None,
            )
        except RateLimitExceeded as exc:
            return _rate_limited(exc, request)
        except ReauthenticationFailed as exc:
            raise ValidationError({"password": [str(exc) or SAFE_REAUTH_FAILURE]}) from exc
        except DjangoValidationError as exc:
            if hasattr(exc, "message_dict"):
                raise ValidationError(exc.message_dict) from exc
            raise ValidationError({"non_field_errors": exc.messages}) from exc
        return Response(
            OrganizationResponseSerializer(
                {
                    "organization": _organization_payload(organization),
                    "requestId": _request_id(request),
                }
            ).data
        )


def _operator_lifecycle_response(
    request: Request,
    organization_id,
    action,
) -> Response:  # type: ignore[no-untyped-def]
    actor = _require_actor(request)
    organization = get_operator_organization(actor=actor, organization_id=organization_id)
    serializer = OrganizationLifecycleSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    try:
        reauthenticate(
            actor=actor,
            password=serializer.validated_data["password"],
            totp_code=serializer.validated_data.get("totpCode") or None,
        )
        organization = action(organization=organization)
    except ReauthenticationFailed as exc:
        raise ValidationError({"password": [str(exc) or SAFE_REAUTH_FAILURE]}) from exc
    except DjangoValidationError as exc:
        if hasattr(exc, "message_dict"):
            raise ValidationError(exc.message_dict) from exc
        raise ValidationError({"non_field_errors": exc.messages}) from exc
    return Response(
        OrganizationResponseSerializer(
            {
                "organization": _organization_payload(organization),
                "requestId": _request_id(request),
            }
        ).data
    )


class OperatorSuspendView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = OrganizationLifecycleSerializer

    @method_decorator(csrf_protect)
    @extend_schema(
        request=OrganizationLifecycleSerializer,
        responses={200: OrganizationResponseSerializer},
    )
    def post(self, request: Request, organization_id) -> Response:  # type: ignore[no-untyped-def]
        return _operator_lifecycle_response(request, organization_id, suspend_organization)


class OperatorUnsuspendView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = OrganizationLifecycleSerializer

    @method_decorator(csrf_protect)
    @extend_schema(
        request=OrganizationLifecycleSerializer,
        responses={200: OrganizationResponseSerializer},
    )
    def post(self, request: Request, organization_id) -> Response:  # type: ignore[no-untyped-def]
        return _operator_lifecycle_response(request, organization_id, unsuspend_organization)


class OperatorMarkDeletedView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = OrganizationLifecycleSerializer

    @method_decorator(csrf_protect)
    @extend_schema(
        request=OrganizationLifecycleSerializer,
        responses={200: OrganizationResponseSerializer},
    )
    def post(self, request: Request, organization_id) -> Response:  # type: ignore[no-untyped-def]
        return _operator_lifecycle_response(request, organization_id, mark_organization_deleted)
