from django.contrib import admin
from django.urls import include, path

from config.schema import PublicSchemaView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/schema", PublicSchemaView.as_view(), name="schema"),
    path("api/v1/", include("health.urls")),
    path("api/v1/", include("identity.urls")),
    path("api/v1/", include("tenancy.urls")),
]
