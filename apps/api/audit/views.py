from __future__ import annotations

from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import NotAuthenticated
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.models import AuditEvent
from audit.redaction import redact_audit_value
from audit.serializers import AuditEventListSerializer
from identity.authentication import SessionAuthenticationWithChallenge
from identity.models import User
from tenancy.access import require_authorized

AUDIT_LIST_LIMIT = 100


def _require_actor(request: Request) -> User:
    actor = request.user
    if not isinstance(actor, User) or not actor.is_authenticated:
        raise NotAuthenticated("Authentication required.")
    return actor


def _event_payload(event: AuditEvent) -> dict:
    return {
        "id": event.id,
        "actorId": event.actor_id,
        "targetType": event.target_type,
        "targetId": event.target_id,
        "event": event.event,
        "occurredAt": event.occurred_at,
        "requestId": event.request_id,
        "before": redact_audit_value(event.before),
        "after": redact_audit_value(event.after),
        "reason": event.reason,
    }


class AuditEventCollectionView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = AuditEventListSerializer

    @extend_schema(responses={200: AuditEventListSerializer})
    def get(self, request: Request, organization_id) -> Response:  # type: ignore[no-untyped-def]
        actor = _require_actor(request)
        organization, _membership = require_authorized(
            actor=actor,
            organization_id=organization_id,
            action="audit.read",
        )
        events = list(
            AuditEvent.objects.filter(organization=organization).order_by("-occurred_at", "-id")[
                :AUDIT_LIST_LIMIT
            ]
        )
        return Response(
            AuditEventListSerializer(
                {
                    "events": [_event_payload(event) for event in events],
                    "requestId": getattr(request, "request_id", ""),
                }
            ).data
        )
