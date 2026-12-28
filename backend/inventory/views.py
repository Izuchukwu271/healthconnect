from django.db import transaction
from django.db.models import ProtectedError
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import filters, generics, mixins, permissions, viewsets
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from core.models import AuditLog
from core.permissions import IsFacilityMember

from . import alerts
from .models import Batch, Medicine, StockTransaction
from .serializers import (BatchSerializer, InventorySettingsSerializer,
                          MedicineSerializer,
                          StockTransactionSerializer)
from .services import move_stock


class CanManageInventory(IsFacilityMember):
    """Everyone in the facility can read; only these roles can change."""

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if request.method in permissions.SAFE_METHODS:
            return True
        return request.user.role in ("admin", "inventory_officer")


class AuditedViewSet(viewsets.ModelViewSet):
    permission_classes = [CanManageInventory]
    filter_backends = [filters.SearchFilter]

    def log(self, action, target):
        user = self.request.user
        AuditLog.objects.create(
            facility=user.facility, actor=user,
            action=f"{self.basename}.{action}", target=str(target)[:150])

    @transaction.atomic
    def perform_create(self, serializer):
        self.log("created", self.save_new(serializer).pk)

    def save_new(self, serializer):
        return serializer.save()

    @transaction.atomic
    def perform_update(self, serializer):
        self.log("updated", serializer.save().pk)

    @transaction.atomic
    def perform_destroy(self, instance):
        pk = instance.pk
        try:
            instance.delete()
        except ProtectedError:
            raise ValidationError("Cannot delete: other records depend on this one.")
        self.log("deleted", pk)


class MedicineViewSet(AuditedViewSet):
    serializer_class = MedicineSerializer
    search_fields = ["name", "form", "strength"]

    def get_queryset(self):
        return Medicine.objects.filter(facility=self.request.user.facility)

    def save_new(self, serializer):
        return serializer.save(facility=self.request.user.facility)


class BatchViewSet(AuditedViewSet):
    serializer_class = BatchSerializer
    search_fields = ["batch_number", "medicine__name"]

    def get_queryset(self):
        return Batch.objects.filter(
            medicine__facility=self.request.user.facility).select_related("medicine")


class StockTransactionViewSet(mixins.CreateModelMixin, mixins.ListModelMixin,
                              mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """No update or delete: stock history stays as recorded."""

    serializer_class = StockTransactionSerializer
    permission_classes = [CanManageInventory]
    filter_backends = [filters.SearchFilter]
    search_fields = ["batch__batch_number", "batch__medicine__name"]

    def get_queryset(self):
        qs = StockTransaction.objects.filter(
            batch__medicine__facility=self.request.user.facility
        ).select_related("performed_by", "batch__medicine")
        if self.request.query_params.get("batch"):
            qs = qs.filter(batch_id=self.request.query_params["batch"])
        return qs

    def perform_create(self, serializer):
        data = serializer.validated_data
        serializer.instance = move_stock(
            data["batch"], data["kind"], data["quantity"], self.request.user)


class AlertsView(generics.GenericAPIView):
    """Current expiry and low-stock alerts for the caller's facility."""

    permission_classes = [IsFacilityMember]
    serializer_class = None

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        facility = request.user.facility
        return Response({"expiry": alerts.expiry_alerts(facility),
                         "low_stock": alerts.low_stock_alerts(facility)})


class InventorySettingsView(generics.RetrieveUpdateAPIView):
    serializer_class = InventorySettingsSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_permissions(self):
        return [CanManageInventory()]

    def get_object(self):
        return self.request.user.facility


class AvailabilityView(generics.GenericAPIView):
    """Where else is a medicine in stock? Other facilities that allow sharing."""

    permission_classes = [IsFacilityMember]
    serializer_class = None

    @extend_schema(parameters=[OpenApiParameter("search", str, required=True)],
                   responses=OpenApiTypes.OBJECT)
    def get(self, request):
        term = request.query_params.get("search", "").strip()
        if len(term) < 3:  # prevents dumping every facility's stock
            raise ValidationError({"search": "Enter at least 3 characters."})
        return Response({"results": alerts.availability(request.user, term)})
