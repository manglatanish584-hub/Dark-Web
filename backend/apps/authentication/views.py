"""Session-based JSON authentication endpoints for the React SPA.

Uses Django's built-in session authentication and CSRF protection; no JWT,
no tokens in localStorage, and no changes to existing API permission classes.
"""

from django.contrib.auth import authenticate, login, logout
from django.middleware.csrf import get_token
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import LoginSerializer


def serialize_user(user):
    """Return only non-sensitive identity fields needed by the SPA."""
    if user is None or not user.is_authenticated:
        return None
    return {
        "id": user.pk,
        "username": user.username,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "is_staff": bool(user.is_staff),
        "is_superuser": bool(user.is_superuser),
    }


class CsrfTokenView(APIView):
    """Ensure the csrftoken cookie is set for session-authenticated writes."""

    authentication_classes = []
    permission_classes = []

    def get(self, request):
        # get_token expects a Django HttpRequest; CsrfViewMiddleware then sets
        # the cookie on the response for the SPA's X-CSRFToken header.
        get_token(request._request)
        return Response({"detail": "CSRF cookie set."}, status=status.HTTP_200_OK)


class SessionUserView(APIView):
    """Report the current Django session state without leaking user details."""

    def get(self, request):
        user = serialize_user(request.user)
        return Response(
            {"authenticated": user is not None, "user": user},
            status=status.HTTP_200_OK,
        )


class SessionLoginView(APIView):
    """Authenticate credentials and create a Django session cookie.

    Keeps DRF's default SessionAuthentication so CSRF is enforced when a
    session already exists, while still allowing anonymous logins.
    """

    permission_classes = []

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = authenticate(
            request,
            username=serializer.validated_data["username"],
            password=serializer.validated_data["password"],
        )
        if user is None or not user.is_active:
            return Response(
                {"detail": "Invalid username or password."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        login(request, user)
        return Response(
            {"authenticated": True, "user": serialize_user(user)},
            status=status.HTTP_200_OK,
        )


class SessionLogoutView(APIView):
    """Flush the Django session and clear the authenticated state."""

    def post(self, request):
        logout(request)
        return Response(
            {"authenticated": False, "user": None},
            status=status.HTTP_200_OK,
        )
