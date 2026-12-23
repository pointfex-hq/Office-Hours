"""JWT bearer authentication for JSON APIs alongside browser sessions."""
from django.contrib.auth.models import AnonymousUser

from accounts.tokens import TokenError, user_from_token


class JWTAuthenticationMiddleware:
    """Resolve request.user from an ``Authorization: Bearer`` access token.

    Session authentication stays first-class for server-rendered pages; the
    token path makes the same endpoints usable from the SPA layer and scripts.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        header = request.META.get("HTTP_AUTHORIZATION", "")
        if header.lower().startswith("bearer "):
            token = header[7:].strip()
            try:
                request.user = user_from_token(token)
                request._jwt_authenticated = True
                # Bearer tokens are not sent automatically by browsers, so
                # cookie-based CSRF protection does not apply to these calls.
                request._dont_enforce_csrf_checks = True
            except TokenError:
                request._jwt_invalid = True
                if not request.user.is_authenticated:
                    request.user = AnonymousUser()
        return self.get_response(request)
