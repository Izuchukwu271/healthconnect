from django.db.models import Count, ProtectedError
from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import filters, generics, mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from core.permissions import IsFacilityMember

from . import services
from .models import LabRequest, Patient
from .report import result_pdf
from .serializers import (LabRequestSerializer, PatientSerializer, ResultInputSerializer,
                          SpecimenInputSerializer)

# Who may touch patient data (FR-PAT-02). Admins and managers get counts only.
CLINICAL = ("clinician",)
LAB = ("lab_personnel",)


def roles(*allowed):
    class RolePermission(IsFacilityMember):
        def has_permission(self, request, view):
            return super().has_permission(request, view) and request.user.role in allowed
    return RolePermission


class PatientViewSet(viewsets.ModelViewSet):
    serializer_class = PatientSerializer
    filter_backends = [filters.SearchFilter]
    search_fields = ["full_name", "patient_number"]

    def get_permissions(self):
        allowed = CLINICAL + LAB if self.request.method in ("GET", "HEAD", "OPTIONS") else CLINICAL
        return [roles(*allowed)()]

    def get_queryset(self):
        return Patient.objects.filter(facility=self.request.user.facility)

    def perform_create(self, serializer):
        patient = serializer.save(facility=self.request.user.facility)
        services.audit(self.request.user, "patient.created", patient.patient_number)

    def perform_update(self, serializer):
        patient = serializer.save()
        services.audit(self.request.user, "patient.updated", patient.patient_number)

    def perform_destroy(self, instance):
        number = instance.patient_number
        try:
            instance.delete()
        except ProtectedError:
            raise ValidationError("Cannot delete a patient who has laboratory requests.")
        services.audit(self.request.user, "patient.deleted", number)

    def retrieve(self, request, *args, **kwargs):
        patient = self.get_object()
        services.audit(request.user, "patient.viewed", patient.patient_number)  # access log
        return Response(self.get_serializer(patient).data)


class LabRequestViewSet(mixins.CreateModelMixin, mixins.ListModelMixin,
                        mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = LabRequestSerializer
    filter_backends = [filters.SearchFilter]
    search_fields = ["patient__full_name", "patient__patient_number", "test_name"]

    def get_permissions(self):
        if self.action == "create":
            return [roles(*CLINICAL)()]
        if self.action in ("specimen", "result", "validate", "cancel"):
            return super().get_permissions()  # uses the action's own role rule
        return [roles(*CLINICAL, *LAB)()]

    def get_queryset(self):
        qs = LabRequest.objects.filter(facility=self.request.user.facility).select_related(
            "patient", "requested_by", "specimen", "result", "bill")
        params = self.request.query_params
        if params.get("status"):
            qs = qs.filter(status=params["status"])
        if params.get("patient"):
            qs = qs.filter(patient_id=params["patient"])
        return qs

    def perform_create(self, serializer):
        data = serializer.validated_data
        serializer.instance = services.create_request(
            self.request.user, data["patient"], data["test_name"],
            data.get("priority", "routine"))

    def respond(self, req):
        req = self.get_queryset().get(pk=req.pk)
        return Response(self.get_serializer(req).data)

    @extend_schema(request=SpecimenInputSerializer, responses=LabRequestSerializer)
    @action(detail=True, methods=["post"], permission_classes=[roles(*LAB)])
    def specimen(self, request, pk=None):
        req = self.get_object()
        data = SpecimenInputSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        v = data.validated_data
        services.record_specimen(req, request.user, v["accepted"], v["specimen_type"],
                                 v.get("collected_at"), v["rejection_reason"])
        return self.respond(req)

    @extend_schema(request=ResultInputSerializer, responses=LabRequestSerializer)
    @action(detail=True, methods=["post"], permission_classes=[roles(*LAB)])
    def result(self, request, pk=None):
        req = self.get_object()
        data = ResultInputSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        v = data.validated_data
        services.record_result(req, request.user, v["value"], v["unit"],
                               v["reference_range"], v["notes"])
        return self.respond(req)

    @extend_schema(request=None, responses=LabRequestSerializer)
    @action(detail=True, methods=["post"], permission_classes=[roles(*LAB)])
    def validate(self, request, pk=None):
        req = self.get_object()
        services.validate_result(req, request.user)
        return self.respond(req)

    @extend_schema(request=None, responses=LabRequestSerializer)
    @action(detail=True, methods=["post"], permission_classes=[roles(*CLINICAL)])
    def cancel(self, request, pk=None):
        req = self.get_object()
        services.cancel(req, request.user)
        return self.respond(req)

    @extend_schema(responses=OpenApiTypes.BINARY)
    @action(detail=True, methods=["get"])
    def report(self, request, pk=None):
        req = self.get_object()
        if req.status != LabRequest.Status.VALIDATED:
            raise ValidationError("A report exists only for a validated result.")
        services.audit(request.user, "lab.report_viewed", req.request_number)
        response = HttpResponse(result_pdf(req), content_type="application/pdf")
        response["Content-Disposition"] = f'inline; filename="{req.request_number}.pdf"'
        response["Cache-Control"] = "no-store"
        return response


class SummaryView(generics.GenericAPIView):
    """Counts only, no patient details: safe for managers and admins (dashboard)."""

    permission_classes = [roles(*CLINICAL, *LAB, "facility_manager", "admin")]
    serializer_class = None

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        facility = request.user.facility
        by_status = dict(LabRequest.objects.filter(facility=facility)
                         .values_list("status").annotate(n=Count("id")))
        return Response({"patients": Patient.objects.filter(facility=facility).count(),
                         "requests_by_status": by_status})
