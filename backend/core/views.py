from datetime import timedelta

from django.db import connection, transaction
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework import generics, permissions, status
from rest_framework.response import Response

from .models import AuditLog, SecurityEvent, User
from .permissions import IsAdminOrAuditor, IsFacilityAdmin, IsFacilityMember
from .serializers import (AuditLogSerializer, FacilityProfileSerializer, MeSerializer,
                          SecurityEventSerializer,
                          RegisterFacilitySerializer, UserSerializer)


class RegisterFacilityView(generics.GenericAPIView):
    serializer_class = RegisterFacilitySerializer
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response({"facility_id": user.facility_id, "username": user.username},
                        status=status.HTTP_201_CREATED)


class MeView(generics.RetrieveAPIView):
    serializer_class = MeSerializer
    permission_classes = [IsFacilityMember]

    def get_object(self):
        return self.request.user


class UserListCreateView(generics.ListCreateAPIView):
    serializer_class = UserSerializer
    permission_classes = [IsFacilityAdmin]

    def get_queryset(self):
        # Tenant isolation: never query beyond the caller's facility.
        return User.objects.filter(facility=self.request.user.facility).order_by("id")

    @transaction.atomic
    def perform_create(self, serializer):
        actor = self.request.user
        user = serializer.save(facility=actor.facility)
        AuditLog.objects.create(facility=actor.facility, actor=actor,
                                action="user.created", target=user.username)


class AuditLogListView(generics.ListAPIView):
    serializer_class = AuditLogSerializer
    permission_classes = [IsAdminOrAuditor]

    def get_queryset(self):
        return AuditLog.objects.filter(
            facility=self.request.user.facility).select_related("actor")


class FacilityProfileView(generics.RetrieveUpdateAPIView):
    """The admin can set the facility's surveillance area."""

    serializer_class = FacilityProfileSerializer
    permission_classes = [IsFacilityAdmin]
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return self.request.user.facility


class LoginView(TokenObtainPairView):
    """Login that records successes and failures (FR-ERP-05)."""

    def record(self, request, event):
        username = str(request.data.get("username", ""))[:150]
        user = User.objects.filter(username=username).first()
        SecurityEvent.objects.create(
            event=event, username=username, facility=user.facility if user else None,
            ip_address=request.META.get("REMOTE_ADDR"))

    def post(self, request, *args, **kwargs):
        try:
            response = super().post(request, *args, **kwargs)
        except (AuthenticationFailed, InvalidToken, TokenError):
            self.record(request, SecurityEvent.Event.LOGIN_FAILED)
            raise
        self.record(request, SecurityEvent.Event.LOGIN_SUCCESS)
        return response


class SecurityEventListView(generics.ListAPIView):
    serializer_class = SecurityEventSerializer
    permission_classes = [IsAdminOrAuditor]

    def get_queryset(self):
        return SecurityEvent.objects.filter(facility=self.request.user.facility)


class HealthView(generics.GenericAPIView):
    """Basic operational information for the facility administrator (FR-ERP-07)."""

    permission_classes = [IsFacilityAdmin]
    serializer_class = None

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        facility = request.user.facility
        since = timezone.now() - timedelta(hours=24)
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
            database = "ok"
        except Exception:
            return Response({"status": "degraded", "database": "error"}, status=503)
        return Response({
            "status": "ok", "database": database, "server_time": timezone.now(),
            "facility": facility.name,
            "active_users": User.objects.filter(facility=facility, is_active=True).count(),
            "failed_logins_24h": SecurityEvent.objects.filter(
                facility=facility, event="login_failed", created_at__gte=since).count(),
            "audit_events_24h": AuditLog.objects.filter(
                facility=facility, created_at__gte=since).count(),
        })
