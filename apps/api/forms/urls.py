from django.urls import path

from forms.views import (
    DraftFormRuntimeView,
    EntityFormCollectionView,
    EntityFormDetailView,
    PublishedFormRuntimeView,
)

urlpatterns = [
    path(
        "organizations/<uuid:organization_id>/applications/<uuid:application_id>/entities/<uuid:entity_id>/forms",
        EntityFormCollectionView.as_view(),
        name="organization-application-entity-forms",
    ),
    path(
        "organizations/<uuid:organization_id>/applications/<uuid:application_id>/entities/<uuid:entity_id>/forms/<uuid:form_id>",
        EntityFormDetailView.as_view(),
        name="organization-application-entity-form-detail",
    ),
    path(
        "organizations/<uuid:organization_id>/applications/<uuid:application_id>/entities/<uuid:entity_id>/forms/<uuid:form_id>/runtime",
        DraftFormRuntimeView.as_view(),
        name="organization-application-entity-form-draft-runtime",
    ),
    path(
        "organizations/<uuid:organization_id>/entities/<uuid:entity_id>/forms/<uuid:form_id>/runtime",
        PublishedFormRuntimeView.as_view(),
        name="organization-entity-form-runtime",
    ),
]
