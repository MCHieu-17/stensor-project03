"""Session auth endpoints for the web UI and a tiny health check."""

from django.contrib.auth import authenticate, login, logout
from django.http import JsonResponse
from django.middleware.csrf import get_token
from org.permissions import roles_of
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .errors import DomainError


def health(_request):
    return JsonResponse({"status": "ok"})


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField()


def _user_payload(user) -> dict:
    return {"username": user.get_username(), "isStaff": user.is_staff, "roles": roles_of(user)}


@api_view(["GET"])
@permission_classes([AllowAny])
def csrf(request):
    """Sets the csrftoken cookie; the SPA echoes it in ``X-CSRFToken``."""
    return Response({"csrfToken": get_token(request)})


@api_view(["POST"])
@permission_classes([AllowAny])
def login_view(request):
    data = LoginSerializer(data=request.data)
    data.is_valid(raise_exception=True)
    user = authenticate(request, **data.validated_data)
    if user is None:
        raise DomainError("Sai tên đăng nhập hoặc mật khẩu.")
    login(request, user)
    return Response(_user_payload(user))


@api_view(["POST"])
def logout_view(request):
    logout(request)
    return Response({"ok": True})


@api_view(["GET"])
@permission_classes([AllowAny])
def me(request):
    if not request.user.is_authenticated:
        return Response({"error": "Chưa đăng nhập."}, status=401)
    return Response(_user_payload(request.user))
