from __future__ import annotations

from django.contrib.sessions.models import Session
from django.utils import timezone

from identity.models import User


def revoke_user_sessions(user: User, *, keep_session_key: str | None = None) -> int:
    """Delete database sessions for the given user. Returns the number removed."""
    user_id = str(user.pk)
    removed = 0
    for session in Session.objects.filter(expire_date__gte=timezone.now()).iterator():
        if keep_session_key and session.session_key == keep_session_key:
            continue
        try:
            data = session.get_decoded()
        except Exception:
            continue
        if str(data.get("_auth_user_id", "")) == user_id:
            session.delete()
            removed += 1
    return removed
