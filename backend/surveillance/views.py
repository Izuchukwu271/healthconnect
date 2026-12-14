from django.db.models import Count, Sum
from django.db.models.functions import TruncMonth, TruncWeek
from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from core.models import Facility
from core.permissions import IsFacilityMember

from . import services
from .models import AlertThreshold, Disease, DiseaseReport, SurveillanceAlert
from .report import summary_pdf
from .serializers import (AlertSerializer, DiseaseSerializer, InvestigationSerializer,
                          ReportSerializer, ReturnSerializer, ThresholdSerializer)

SAFE = ("GET", "HEAD", "OPTIONS")


def is_authority(user):
    return user.facility.kind == Facility.Kind.REGULATOR


class IsAnalyst(IsFacilityMember):
    """Public-health authority staff: review, thresholds, alerts, national summaries."""

    def has_permission(self, request, view):
        return (super().has_permission(request, view) and is_authority(request.user)
                and request.user.role in ("surveillance_officer", "admin"))


class IsReporter(IsFacilityMember):
    """Facility staff who submit and correct their own facility's reports."""

    def has_permission(self, request, view):
        return (super().has_permission(request, view) and not is_authority(request.user)
                and request.user.role in services.REPORTER_ROLES)


class AnalystOrReporter(IsFacilityMember):
    def has_permission(self, request, view):
        return IsAnalyst().has_permission(request, view) or \
            IsReporter().has_permission(request, view)


class DiseaseViewSet(viewsets.ModelViewSet):
    serializer_class = DiseaseSerializer
    queryset = Disease.objects.all()

    def get_permissions(self):
        return [IsFacilityMember() if self.request.method in SAFE else IsAnalyst()]

    def perform_destroy(self, instance):
        if instance.reports.exists() or instance.alerts.exists():
            raise ValidationError("This disease has reports: deactivate it instead.")
        instance.delete()


class ThresholdViewSet(viewsets.ModelViewSet):
    serializer_class = ThresholdSerializer
    permission_classes = [IsAnalyst]
    queryset = AlertThreshold.objects.select_related("disease")


class ReportViewSet(viewsets.ModelViewSet):
    serializer_class = ReportSerializer

    def get_permissions(self):
        if self.action in ("accept", "return_report"):
            return [IsAnalyst()]
        if self.action in ("list", "retrieve"):
            return [AnalystOrReporter()]
        return [IsReporter()]

    def get_queryset(self):
        qs = DiseaseReport.objects.select_related("facility", "disease").prefetch_related(
            "events__actor")
        user = self.request.user
        if not is_authority(user):
            qs = qs.filter(facility=user.facility)
        params = self.request.query_params
        for key in ("status", "disease"):
            if params.get(key):
                qs = qs.filter(**{key if key == "status" else "disease_id": params[key]})
        return qs

    def perform_create(self, serializer):
        d = serializer.validated_data
        serializer.instance = services.submit(
            self.request.user, d["disease"], d["report_date"], d["case_count"])

    def perform_update(self, serializer):
        serializer.instance = services.correct(
            serializer.instance, self.request.user, **serializer.validated_data)

    def perform_destroy(self, instance):
        if instance.status == DiseaseReport.Status.ACCEPTED:
            raise ValidationError("An accepted report cannot be deleted.")
        services.audit(self.request.user, "disease_report.deleted", f"DR-{instance.pk}")
        instance.delete()

    @extend_schema(request=None, responses=ReportSerializer)
    @action(detail=True, methods=["post"])
    def accept(self, request, pk=None):
        report = self.get_object()
        services.accept(report, request.user)
        return Response(self.get_serializer(self.get_queryset().get(pk=report.pk)).data)

    @extend_schema(request=ReturnSerializer, responses=ReportSerializer)
    @action(detail=True, methods=["post"], url_path="return")
    def return_report(self, request, pk=None):
        report = self.get_object()
        data = ReturnSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.return_report(report, request.user, data.validated_data["note"])
        return Response(self.get_serializer(self.get_queryset().get(pk=report.pk)).data)


class AlertViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = AlertSerializer
    permission_classes = [IsAnalyst]

    def get_queryset(self):
        qs = SurveillanceAlert.objects.select_related("disease").prefetch_related(
            "investigations__investigator")
        if self.request.query_params.get("status"):
            qs = qs.filter(status=self.request.query_params["status"])
        return qs

    @extend_schema(request=InvestigationSerializer, responses=InvestigationSerializer)
    @action(detail=True, methods=["post"])
    def investigate(self, request, pk=None):
        alert = self.get_object()
        data = InvestigationSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        record = services.investigate(alert, request.user, data.validated_data["findings"],
                                      data.validated_data["outcome"])
        return Response(InvestigationSerializer(record).data, status=201)


GROUPS = {
    "disease": ("disease__name",), "area": ("area",), "facility": ("facility__name",),
    "week": ("period",), "month": ("period",),
}


def summary_rows(request):
    """Accepted reports only. Authority sees all facilities; others see their own."""
    p = request.query_params
    group_by = p.get("group_by", "disease")
    if group_by not in GROUPS:
        raise ValidationError({"group_by": f"Use one of: {', '.join(GROUPS)}."})
    qs = DiseaseReport.objects.filter(status=DiseaseReport.Status.ACCEPTED)
    if not is_authority(request.user):
        qs = qs.filter(facility=request.user.facility)
    if p.get("date_from"):
        qs = qs.filter(report_date__gte=p["date_from"])
    if p.get("date_to"):
        qs = qs.filter(report_date__lte=p["date_to"])
    if p.get("disease"):
        qs = qs.filter(disease_id=p["disease"])
    if group_by == "week":
        qs = qs.annotate(period=TruncWeek("report_date"))
    elif group_by == "month":
        qs = qs.annotate(period=TruncMonth("report_date"))
    rows = qs.values(GROUPS[group_by][0]).annotate(
        cases=Sum("case_count"), reports=Count("id")).order_by(GROUPS[group_by][0])
    return [{"group": r[GROUPS[group_by][0]], "cases": r["cases"], "reports": r["reports"]}
            for r in rows]


class SummaryView(generics.GenericAPIView):
    permission_classes = [AnalystOrReporter]
    serializer_class = None

    @extend_schema(parameters=[OpenApiParameter("group_by", str), OpenApiParameter("date_from", str),
                               OpenApiParameter("date_to", str), OpenApiParameter("disease", int)],
                   responses=OpenApiTypes.OBJECT)
    def get(self, request):
        data = {"results": summary_rows(request)}
        if is_authority(request.user):  # dashboard figures
            data["open_alerts"] = SurveillanceAlert.objects.exclude(status="closed").count()
            data["pending_reports"] = DiseaseReport.objects.filter(status="submitted").count()
        return Response(data)


class SummaryPdfView(generics.GenericAPIView):
    permission_classes = [AnalystOrReporter]
    serializer_class = None

    @extend_schema(responses=OpenApiTypes.BINARY)
    def get(self, request):
        scope = "All facilities" if is_authority(request.user) else request.user.facility.name
        pdf = summary_pdf("Disease Surveillance Summary", scope, summary_rows(request))
        response = HttpResponse(pdf, content_type="application/pdf")
        response["Content-Disposition"] = 'inline; filename="surveillance-summary.pdf"'
        return response
