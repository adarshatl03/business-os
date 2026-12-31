"""Public OpenAPI schema view. Other API routes default to authenticated access."""

from drf_spectacular.views import SpectacularAPIView
from rest_framework.permissions import AllowAny


class PublicSchemaView(SpectacularAPIView):
    authentication_classes: list = []
    permission_classes = [AllowAny]
