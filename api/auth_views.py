from django.contrib.auth import authenticate, login
from django.contrib.auth.models import User
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response


@api_view(["POST"])
@permission_classes([AllowAny])
def session_login(request: Request) -> Response:
    """
    I built this endpoint for the internal staff dashboard.
    Staff members log in with username and password and get a session cookie.

    """
    username = request.data.get("username")
    password = request.data.get("password")

    if not username or not password:
        return Response(
            {"error": "username and password are required", "field": "username", "code": 400},
            status=status.HTTP_400_BAD_REQUEST,
        )

    user = authenticate(request, username=username, password=password)

    if user is None:
        return Response(
            {"error": "invalid credentials", "field": "username", "code": 401},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    login(request, user)

    return Response(
        {
            "message": "login successful",
            "user": user.username,
            "is_staff": user.is_staff,
        },
        status=status.HTTP_200_OK,
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def token_login(request: Request) -> Response:
    """
    I built this endpoint for API consumers mobile apps, field agent tools,
    and lending partner integrations.

    Instead of sending username and password with every request,
    the caller exchanges credentials once for a token.
    They then put that token in the Authorization header for every
    subsequent request.

     like an M-PESA PIN you enter it once to unlock the service,
    then the system recognises you by your account number going forward.
    """
    username = request.data.get("username")
    password = request.data.get("password")

    if not username or not password:
        return Response(
            {"error": "username and password are required", "field": "username", "code": 400},
            status=status.HTTP_400_BAD_REQUEST,
        )

    user = authenticate(request, username=username, password=password)

    if user is None:
        return Response(
            {"error": "invalid credentials", "field": "username", "code": 401},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    #  if the user already has a token we return it,
    # if not we create a new one  no duplicates
    token, _ = Token.objects.get_or_create(user=user)

    return Response(
        {
            "token": token.key,
            "access": token.key,
            "user": user.username,
            "is_staff": user.is_staff,
        },
        status=status.HTTP_200_OK,
    )