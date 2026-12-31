from django.urls import path

from policy.role_views import (
    MembershipRoleCollectionView,
    MembershipRoleDetailView,
    RoleCollectionView,
)
from policy.views import (
    OperatorSupportGrantCollectionView,
    OperatorSupportView,
    OwnerSupportGrantApproveView,
    OwnerSupportGrantCollectionView,
    SupportGrantRevokeView,
)

urlpatterns = [
    path(
        "operator/organizations/<uuid:organization_id>/support-grants",
        OperatorSupportGrantCollectionView.as_view(),
        name="operator-support-grants",
    ),
    path(
        "operator/organizations/<uuid:organization_id>/support-view",
        OperatorSupportView.as_view(),
        name="operator-support-view",
    ),
    path(
        "organizations/<uuid:organization_id>/roles",
        RoleCollectionView.as_view(),
        name="organization-roles",
    ),
    path(
        "organizations/<uuid:organization_id>/members/<uuid:membership_id>/roles",
        MembershipRoleCollectionView.as_view(),
        name="organization-member-roles",
    ),
    path(
        "organizations/<uuid:organization_id>/members/<uuid:membership_id>/roles/<slug:role_key>",
        MembershipRoleDetailView.as_view(),
        name="organization-member-role-detail",
    ),
    path(
        "organizations/<uuid:organization_id>/support-grants",
        OwnerSupportGrantCollectionView.as_view(),
        name="organization-support-grants",
    ),
    path(
        "organizations/<uuid:organization_id>/support-grants/<uuid:grant_id>/approve",
        OwnerSupportGrantApproveView.as_view(),
        name="organization-support-grant-approve",
    ),
    path(
        "organizations/<uuid:organization_id>/support-grants/<uuid:grant_id>/revoke",
        SupportGrantRevokeView.as_view(),
        name="organization-support-grant-revoke",
    ),
]
