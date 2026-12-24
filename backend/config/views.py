from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework.decorators import api_view
from rest_framework.response import Response


@api_view(["GET"])
@ensure_csrf_cookie
def health_check(request):
    """Basic health-check endpoint for service monitoring."""
    return Response(
        {
            "status": "success",
            "message": "Dark Web Intelligence API is running",
        }
    )
