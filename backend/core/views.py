from django.conf import settings
from django.contrib.auth import authenticate
from django.db import connection
from django.http import FileResponse, HttpResponse
from rest_framework import serializers
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from core.models import User


class UserSerializer(serializers.ModelSerializer):
    display_name = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = ["id", "username", "display_name", "role"]


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def login(request):
    user = authenticate(username=request.data.get("username", ""), password=request.data.get("password", ""))
    if user is None:
        return Response({"error": "invalid_credentials", "detail": "Wrong username or password."}, status=400)
    token, _ = Token.objects.get_or_create(user=user)
    return Response({"token": token.key, "user": UserSerializer(user).data})


@api_view(["GET"])
def me(request):
    return Response(UserSerializer(request.user).data)


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def demo_users(request):
    """The login screen lists demo accounts so a reviewer can switch roles in one click."""
    users = User.objects.filter(username__in=DEMO_USERNAMES).order_by("role", "username")
    return Response(UserSerializer(users, many=True).data)


DEMO_USERNAMES = ["riya", "arjun", "meera", "guest"]


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def health(request):
    from recruiting.models import Candidate, Job

    body = {"status": "ok"}
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        body["db"] = {"ok": True, "engine": connection.vendor}
        body["counts"] = {"jobs": Job.objects.count(), "candidates": Candidate.objects.count()}
    except Exception as exc:
        body["status"] = "degraded"
        body["db"] = {"ok": False, "error": str(exc)[:200]}

    body["llm"] = {
        "provider": settings.LLM_PROVIDER,
        "configured": bool(settings.LLM_API_KEY),
    }
    return Response(body, status=200 if body["status"] == "ok" else 503)


class Pagination(PageNumberPagination):
    """Default 25 per page; the pipeline board asks for up to 200 with ?page_size=."""

    page_size = 25
    page_size_query_param = "page_size"
    max_page_size = 200


def spa(request):
    """Serve the React app for any non-API route so client-side routing works on reload."""
    index = settings.FRONTEND_DIST / "index.html"
    if not index.is_file():
        return HttpResponse(
            "Hiring Desk API. The web app is deployed separately; health check at /health.\n"
            "Running locally? `python run.py` builds the frontend and serves both on one port.",
            status=404,
            content_type="text/plain",
        )
    return FileResponse(index.open("rb"), content_type="text/html")
