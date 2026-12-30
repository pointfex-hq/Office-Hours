"""JWT bearer authentication for JSON APIs alongside browser sessions."""
from django.contrib.auth.models import AnonymousUser

from accounts.tokens import TokenError, user_from_token


def user_approved(user):
    """Whether the user may use the service (admin/superuser or approved)."""
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "is_superuser", False) or getattr(user, "is_staff", False):
        return True
    profile = getattr(user, "profile", None)
    if profile is not None:
        return bool(profile.is_approved)
    try:
        from accounts.models import Profile

        profile = Profile.objects.get(user=user)
        return bool(profile.is_approved)
    except Exception:
        return False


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
