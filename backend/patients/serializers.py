from django.utils import timezone
from rest_framework import serializers

from .models import LabRequest, LabResult, Patient, Specimen


class PatientSerializer(serializers.ModelSerializer):
    class Meta:
        model = Patient
        fields = ["id", "patient_number", "full_name", "date_of_birth", "sex",
                  "phone", "created_at"]
        read_only_fields = ["patient_number"]

    def validate_date_of_birth(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError("Date of birth cannot be in the future.")
        return value

    def validate(self, attrs):
        name = attrs.get("full_name", getattr(self.instance, "full_name", None))
        dob = attrs.get("date_of_birth", getattr(self.instance, "date_of_birth", None))
        same = Patient.objects.filter(facility=self.context["request"].user.facility,
                                      full_name__iexact=name, date_of_birth=dob)
        if self.instance:
            same = same.exclude(pk=self.instance.pk)
        if same.exists():
            raise serializers.ValidationError("This patient is already registered.")
        return attrs

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if self.context["request"].user.role != "clinician":
            data.pop("phone")  # minimum disclosure: lab staff do not need it
        return data


class SpecimenSerializer(serializers.ModelSerializer):
    class Meta:
        model = Specimen
        fields = ["specimen_type", "collected_at", "status", "rejection_reason"]


class ResultSerializer(serializers.ModelSerializer):
    recorded_by = serializers.CharField(source="recorded_by.username")
    validated_by = serializers.CharField(source="validated_by.username", default=None)

    class Meta:
        model = LabResult
        fields = ["value", "unit", "reference_range", "notes", "recorded_by",
                  "recorded_at", "validated_by", "validated_at"]


class LabRequestSerializer(serializers.ModelSerializer):
    request_number = serializers.CharField(read_only=True)
    patient_number = serializers.CharField(source="patient.patient_number", read_only=True)
    patient_name = serializers.CharField(source="patient.full_name", read_only=True)
    requested_by = serializers.CharField(source="requested_by.username", read_only=True)
    specimen = SpecimenSerializer(read_only=True)
    result = ResultSerializer(read_only=True)
    bill = serializers.SerializerMethodField()

    class Meta:
        model = LabRequest
        fields = ["id", "request_number", "patient", "patient_number", "patient_name",
                  "test_name", "priority", "status", "requested_by", "created_at",
                  "specimen", "result", "bill"]

    def get_bill(self, obj):
        bill = getattr(obj, "bill", None)
        return {"id": bill.pk, "amount": bill.amount, "status": bill.status} if bill else None
        read_only_fields = ["status"]

    def validate_patient(self, patient):
        if patient.facility_id != self.context["request"].user.facility_id:
            raise serializers.ValidationError("Patient not found.")
        return patient


class SpecimenInputSerializer(serializers.Serializer):
    accepted = serializers.BooleanField()
    specimen_type = serializers.CharField(max_length=80)
    collected_at = serializers.DateTimeField(required=False)
    rejection_reason = serializers.CharField(max_length=150, required=False, allow_blank=True,
                                             default="")


class ResultInputSerializer(serializers.Serializer):
    value = serializers.CharField(max_length=150)
    unit = serializers.CharField(max_length=30, required=False, allow_blank=True, default="")
    reference_range = serializers.CharField(max_length=80, required=False, allow_blank=True,
                                            default="")
    notes = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
