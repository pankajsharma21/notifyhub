import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from notifications.services import fire_trigger

from .models import Order, PasswordResetToken, User
from .serializers import (
    LoginSerializer,
    OrderSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    ProfileUpdateSerializer,
    RegisterSerializer,
    UserSerializer,
)


def _issue_tokens(user):
    refresh = RefreshToken.for_user(user)
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


def _format_local_time(dt=None):
    current = timezone.localtime(dt or timezone.now())
    return current.strftime("%d %b %Y, %I:%M %p")


class RegisterView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        user.last_seen_at = timezone.now()
        user.save(update_fields=["last_seen_at"])
        return Response(
            {
                "tokens": _issue_tokens(user),
                "user": UserSerializer(user).data,
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        now = timezone.now()
        user.last_login = now
        user.last_seen_at = now
        user.last_inactive_1d_notified_at = None
        user.last_inactive_7d_notified_at = None
        user.save(
            update_fields=[
                "last_login",
                "last_seen_at",
                "last_inactive_1d_notified_at",
                "last_inactive_7d_notified_at",
            ]
        )

        logs = fire_trigger(
            "login",
            user=user,
            context={
                "login_time": _format_local_time(now),
            },
        )
        return Response(
            {
                "tokens": _issue_tokens(user),
                "user": UserSerializer(user).data,
                "triggered_notifications": logs,
            }
        )


class LogoutView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        user = request.user
        now = timezone.now()
        user.last_seen_at = now
        user.save(update_fields=["last_seen_at"])

        logs = fire_trigger(
            "logout",
            user=user,
            context={
                "logout_time": _format_local_time(now),
            },
        )

        refresh_token = request.data.get("refresh")
        if refresh_token:
            try:
                token = RefreshToken(refresh_token)
                token.blacklist()
            except TokenError:
                pass

        return Response(
            {
                "detail": "Logged out successfully.",
                "triggered_notifications": logs,
            }
        )


class MeView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        now = timezone.now()
        if not user.last_seen_at or (now - user.last_seen_at) > timedelta(minutes=5):
            user.last_seen_at = now
            user.save(update_fields=["last_seen_at"])
        return Response(UserSerializer(user).data)

    def patch(self, request):
        serializer = ProfileUpdateSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(UserSerializer(request.user).data)


class PasswordResetRequestView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].strip().lower()
        user = User.objects.filter(email=email, is_active=True).first()

        logs = []
        if user:
            raw_token = secrets.token_urlsafe(32)
            token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
            PasswordResetToken.objects.create(
                user=user,
                token_hash=token_hash,
                expires_at=timezone.now() + timedelta(minutes=30),
            )
            reset_url = f"{settings.FRONTEND_URL}/reset-password?token={raw_token}"
            logs = fire_trigger(
                "password_reset",
                user=user,
                context={
                    "reset_url": reset_url,
                    "expiry_minutes": "30",
                },
            )

        payload = {
            "detail": "If an account exists for that email, reset instructions have been triggered.",
        }
        if settings.DEBUG or settings.NOTIFICATION_DRY_RUN:
            payload["triggered_notifications"] = logs
        return Response(payload)


class PasswordResetConfirmView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        raw_token = serializer.validated_data["token"]
        token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        record = PasswordResetToken.objects.select_related("user").filter(token_hash=token_hash).first()

        if not record or not record.is_valid:
            return Response(
                {"detail": "Reset link is invalid or has expired."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = record.user
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])
        record.used_at = timezone.now()
        record.save(update_fields=["used_at"])
        return Response({"detail": "Password updated successfully. You can now sign in."})


class OrderListCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        qs = Order.objects.filter(user=request.user)[:20]
        return Response(OrderSerializer(qs, many=True).data)

    def post(self, request):
        serializer = OrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = serializer.save(user=request.user)
        logs = fire_trigger(
            "order_placed",
            user=request.user,
            context={
                "order_id": order.order_number,
                "item_name": order.item_name,
                "amount": f"INR {order.amount:.2f}",
            },
        )
        return Response(
            {
                "order": OrderSerializer(order).data,
                "triggered_notifications": logs,
            },
            status=status.HTTP_201_CREATED,
        )
