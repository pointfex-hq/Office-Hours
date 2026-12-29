"""DRF JWT authentication backend."""
from django.contrib.auth import get_user_model
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed

from .tokens import TokenError, decode_token

User = get_user_model()


class JWTAuthentication(BaseAuthentication):
    """Authenticate requests using `Authorization: Bearer <jwt>`."""

    keyword = "Bearer"

    def authenticate(self, request):
        auth_header = request.META.get("HTTP_AUTHORIZATION", "")
        if not auth_header:
            return None

        parts = auth_header.split()
        if len(parts) != 2 or parts[0].lower() != self.keyword.lower():
            raise AuthenticationFailed("Invalid Authorization header format.")

        token = parts[1]
        try:
            payload = decode_token(token, expected_type="access")
        except TokenError as exc:
            raise AuthenticationFailed(str(exc)) from exc

        user_id = payload.get("sub")
        try:
            user = User.objects.get(id=user_id, is_active=True)
        except User.DoesNotExist as exc:
            raise AuthenticationFailed("User not found or inactive.") from exc

        return (user, payload)

    def authenticate_header(self, request) -> str:
        return self.keyword
