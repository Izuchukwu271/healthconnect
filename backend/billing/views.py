import json

from django.conf import settings
from django.db.models import Sum
from django.http import HttpResponse
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import generics, mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from core.permissions import IsFacilityMember

from . import services
from .models import Bill, LabTest, Payment
from .providers import get_provider
from .report import receipt_pdf
from .serializers import (BillSerializer, LabTestSerializer, PayInputSerializer,
                          PaymentSerializer, SimulateSerializer)

STAFF = ("clinician", "lab_personnel")                       # may take payments
FINANCE_READ = ("clinician", "lab_personnel", "facility_manager", "admin")


def roles(*allowed):
    class RolePermission(IsFacilityMember):
        def has_permission(self, request, view):
            return super().has_permission(request, view) and request.user.role in allowed
    return RolePermission


class LabTestViewSet(viewsets.ModelViewSet):
    serializer_class = LabTestSerializer

    def get_permissions(self):
        safe = self.request.method in ("GET", "HEAD", "OPTIONS")
        return [roles(*(FINANCE_READ if safe else ("lab_personnel", "admin")))()]

    def get_queryset(self):
        return LabTest.objects.filter(facility=self.request.user.facility)

    def perform_create(self, serializer):
        test = serializer.save(facility=self.request.user.facility)
        services.audit(self.request.user, "lab_test.created", test.name[:150])

    def perform_update(self, serializer):
        test = serializer.save()
        services.audit(self.request.user, "lab_test.updated", test.name[:150])

    def perform_destroy(self, instance):
        services.audit(self.request.user, "lab_test.deleted", instance.name[:150])
        instance.delete()


class BillViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = BillSerializer

    def get_permissions(self):
        if self.action == "pay":
            return [roles(*STAFF)()]
        return [roles(*FINANCE_READ)()]

    def get_queryset(self):
        qs = Bill.objects.filter(facility=self.request.user.facility).select_related(
            "request").prefetch_related("payments__created_by")
        if self.request.query_params.get("status"):
            qs = qs.filter(status=self.request.query_params["status"])
        return qs

    @extend_schema(request=PayInputSerializer, responses=PaymentSerializer)
    @action(detail=True, methods=["post"])
    def pay(self, request, pk=None):
        bill = self.get_object()
        data = PayInputSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        payment = services.start_payment(bill, request.user, **data.validated_data)
        return Response(PaymentSerializer(payment).data, status=201)


class PaymentViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = PaymentSerializer

    def get_permissions(self):
        if self.action in ("refresh", "simulate"):
            return [roles(*STAFF)()]
        return [roles(*FINANCE_READ)()]

    def get_queryset(self):
        return Payment.objects.filter(facility=self.request.user.facility).select_related(
            "bill__request", "created_by")

    @extend_schema(request=None, responses=PaymentSerializer)
    @action(detail=True, methods=["post"])
    def refresh(self, request, pk=None):
        """Ask the provider for the current status (backup if a webhook never arrives)."""
        payment = services.reconcile(self.get_object())
        return Response(PaymentSerializer(payment).data)

    @extend_schema(request=SimulateSerializer, responses=PaymentSerializer)
    @action(detail=True, methods=["post"])
    def simulate(self, request, pk=None):
        """Demo only: play the part of the customer and the provider's webhook."""
        if settings.PAYMENT_PROVIDER != "mock":
            raise ValidationError("Simulation is available only with the mock provider.")
        payment = self.get_object()
        data = SimulateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        payment.mock_outcome = data.validated_data["outcome"]
        payment.save(update_fields=["mock_outcome"])
        raw = json.dumps({"event": "payment.simulated",
                          "data": {"reference": payment.provider_reference}}).encode()
        services.process_webhook(raw, get_provider().sign(raw))  # same path as a real webhook
        payment.refresh_from_db()
        return Response(PaymentSerializer(payment).data)

    @extend_schema(responses=OpenApiTypes.BINARY)
    @action(detail=True, methods=["get"])
    def receipt(self, request, pk=None):
        payment = self.get_object()
        if payment.status != Payment.Status.SUCCESSFUL:
            raise ValidationError("A receipt exists only for a successful payment.")
        services.audit(request.user, "payment.receipt_viewed", payment.receipt_number)
        response = HttpResponse(receipt_pdf(payment), content_type="application/pdf")
        response["Content-Disposition"] = f'inline; filename="{payment.receipt_number}.pdf"'
        response["Cache-Control"] = "no-store"
        return response


class NotchPayWebhookView(APIView):
    """Called by the provider, not by a person: no login, the signature is the credential."""

    authentication_classes = []
    permission_classes = []
    throttle_classes = []

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        signature = request.headers.get("x-notch-signature", "")
        services.process_webhook(request.body, signature)
        return Response({"received": True})


class SummaryView(generics.GenericAPIView):
    permission_classes = [roles(*FINANCE_READ)]
    serializer_class = None

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        facility = request.user.facility
        paid = Payment.objects.filter(facility=facility, status="successful")
        today = paid.filter(updated_at__date=timezone.localdate())
        total = lambda qs: qs.aggregate(t=Sum("amount"))["t"] or 0
        return Response({
            "unpaid_bills": Bill.objects.filter(facility=facility, status="unpaid").count(),
            "collected_today_xaf": total(today), "collected_total_xaf": total(paid),
            "payment_mode": settings.PAYMENT_PROVIDER})
