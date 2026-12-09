from django.db.models import Q
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, permissions, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from core.models import Facility
from core.permissions import IsFacilityMember

from . import services
from .models import RecallAction, RecallNotice
from .serializers import (RecallActionSerializer, RecallNoticeSerializer,
                          RecordSerializer)


def is_regulator(user):
    return user.facility.kind == Facility.Kind.REGULATOR


class CanIssueRecalls(IsFacilityMember):
    """Only safety officers/admins of an authorized (regulator) facility."""

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if request.method in permissions.SAFE_METHODS:
            return True
        return is_regulator(request.user) and request.user.role in ("safety_officer", "admin")


class CanActOnRecalls(IsFacilityMember):
    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if request.method in permissions.SAFE_METHODS:
            return True
        return request.user.role in ("safety_officer", "inventory_officer",
                                     "facility_manager", "admin")


class RecallNoticeViewSet(mixins.CreateModelMixin, mixins.ListModelMixin,
                          mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = RecallNoticeSerializer
    permission_classes = [CanIssueRecalls]

    def get_queryset(self):
        facility = self.request.user.facility
        if is_regulator(self.request.user):
            qs = RecallNotice.objects.filter(issuer=facility)
        else:  # facilities see only notices that affect them
            qs = RecallNotice.objects.filter(actions__facility=facility)
        return qs.prefetch_related("items")

    @extend_schema(request=None, responses=RecallNoticeSerializer)
    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        notice = self.get_object()
        affected = services.activate(notice, request.user)
        notice.refresh_from_db()
        data = self.get_serializer(notice).data
        return Response({**data, "facilities_notified": affected})


class RecallActionViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin,
                          viewsets.GenericViewSet):
    serializer_class = RecallActionSerializer
    permission_classes = [CanActOnRecalls]

    def get_queryset(self):
        user = self.request.user
        scope = Q(facility=user.facility)
        if is_regulator(user):  # the issuer can monitor progress
            scope |= Q(notice__issuer=user.facility)
        return RecallAction.objects.filter(scope).select_related(
            "notice", "facility").prefetch_related("events__actor")

    def get_own_action(self):
        obj = self.get_object()
        if obj.facility_id != self.request.user.facility_id:
            raise ValidationError("Only the affected facility can act on this recall.")
        return obj

    def respond(self, obj):
        obj.refresh_from_db()
        return Response(self.get_serializer(obj).data)

    @extend_schema(request=None, responses=RecallActionSerializer)
    @action(detail=True, methods=["post"])
    def acknowledge(self, request, pk=None):
        obj = self.get_own_action()
        services.acknowledge(obj, request.user)
        return self.respond(obj)

    @extend_schema(request=RecordSerializer, responses=RecallActionSerializer)
    @action(detail=True, methods=["post"])
    def record(self, request, pk=None):
        obj = self.get_own_action()
        data = RecordSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        v = data.validated_data
        services.record_quantities(obj, request.user, v["quarantined_quantity"],
                                   v["disposed_quantity"], v["note"])
        return self.respond(obj)

    @extend_schema(request=None, responses=RecallActionSerializer)
    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        obj = self.get_own_action()
        services.complete(obj, request.user)
        return self.respond(obj)
