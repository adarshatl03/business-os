from django.contrib import admin
from django.urls import include, path

from config.schema import PublicSchemaView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/schema", PublicSchemaView.as_view(), name="schema"),
    path("api/v1/", include("health.urls")),
    path("api/v1/", include("identity.urls")),
    path("api/v1/", include("tenancy.urls")),
    path("api/v1/", include("audit.urls")),
    path("api/v1/", include("policy.urls")),
    path("api/v1/", include("applications.urls")),
    path("api/v1/", include("entities.urls")),
    path("api/v1/", include("forms.urls")),
    path("api/v1/", include("views.urls")),
    path("api/v1/", include("records.urls")),
    path("api/v1/", include("files.urls")),
]
