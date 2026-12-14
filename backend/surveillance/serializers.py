from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

from .models import (AlertThreshold, Disease, DiseaseReport, Investigation, ReportEvent,
                     SurveillanceAlert)
from .services import DISCLAIMER


class DiseaseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Disease
        fields = ["id", "name", "code", "is_active"]


class ThresholdSerializer(serializers.ModelSerializer):
    disease_name = serializers.CharField(source="disease.name", read_only=True)
    threshold_cases = serializers.IntegerField(min_value=1)
    window_days = serializers.IntegerField(min_value=1, max_value=90)

    class Meta:
        model = AlertThreshold
        fields = ["id", "disease", "disease_name", "threshold_cases", "window_days"]


class EventSerializer(serializers.ModelSerializer):
    actor = serializers.CharField(source="actor.username")

    class Meta:
        model = ReportEvent
        fields = ["event", "note", "actor", "created_at"]


class ReportSerializer(serializers.ModelSerializer):
    disease_name = serializers.CharField(source="disease.name", read_only=True)
    facility_name = serializers.CharField(source="facility.name", read_only=True)
    case_count = serializers.IntegerField(min_value=0, max_value=1_000_000)
    events = EventSerializer(many=True, read_only=True)

    class Meta:
        model = DiseaseReport
        fields = ["id", "facility_name", "disease", "disease_name", "report_date",
                  "case_count", "area", "status", "review_note", "created_at", "events"]
        read_only_fields = ["area", "status", "review_note"]

    def validate_disease(self, disease):
        if not disease.is_active:
            raise serializers.ValidationError("This disease is not active for reporting.")
        return disease

    def validate_report_date(self, value):
        today = timezone.localdate()
        if value > today:
            raise serializers.ValidationError("The report date cannot be in the future.")
        if value < today - timedelta(days=365):
            raise serializers.ValidationError("The report date is more than a year old.")
        return value

    def validate(self, attrs):
        facility = self.context["request"].user.facility
        disease = attrs.get("disease", getattr(self.instance, "disease", None))
        date = attrs.get("report_date", getattr(self.instance, "report_date", None))
        same = DiseaseReport.objects.filter(facility=facility, disease=disease, report_date=date)
        if self.instance:
            same = same.exclude(pk=self.instance.pk)
        if same.exists():
            raise serializers.ValidationError(
                "A report for this disease and date already exists: correct it instead.")
        return attrs


class ReturnSerializer(serializers.Serializer):
    note = serializers.CharField(max_length=255)


class InvestigationSerializer(serializers.ModelSerializer):
    investigator = serializers.CharField(source="investigator.username", read_only=True)

    class Meta:
        model = Investigation
        fields = ["id", "investigator", "findings", "outcome", "created_at"]


class AlertSerializer(serializers.ModelSerializer):
    disease_name = serializers.CharField(source="disease.name")
    investigations = InvestigationSerializer(many=True, read_only=True)
    notice = serializers.SerializerMethodField()

    class Meta:
        model = SurveillanceAlert
        fields = ["id", "disease_name", "area", "observed_cases", "threshold_cases",
                  "window_days", "status", "notice", "created_at", "investigations"]

    def get_notice(self, obj):
        return DISCLAIMER
