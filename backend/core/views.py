from django.db import transaction
from rest_framework import generics, permissions, status
from rest_framework.response import Response

from .models import AuditLog, User
from .permissions import IsFacilityAdmin, IsFacilityMember
from .serializers import (AuditLogSerializer, FacilityProfileSerializer, MeSerializer,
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
    permission_classes = [IsFacilityAdmin]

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
