from django.urls import path

from audit.views import AuditEventCollectionView

urlpatterns = [
    path(
        "organizations/<uuid:organization_id>/audit-events",
        AuditEventCollectionView.as_view(),
        name="organization-audit-events",
    ),
]
