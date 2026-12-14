import uuid

from django.db import models

from core.models import Facility, User


class Patient(models.Model):
    """Confidential health data: owned by exactly one facility (FR-PAT-01)."""

    class Sex(models.TextChoices):
        FEMALE = "female"
        MALE = "male"
        OTHER = "other"

    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="patients")
    patient_number = models.CharField(max_length=30, unique=True, editable=False)
    full_name = models.CharField(max_length=150)
    date_of_birth = models.DateField()
    sex = models.CharField(max_length=10, choices=Sex.choices)
    phone = models.CharField(max_length=30, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]

    def save(self, *args, **kwargs):
        if not self.patient_number:  # unique identifier, e.g. P002-000014
            self.patient_number = uuid.uuid4().hex[:30]
            super().save(*args, **kwargs)
            self.patient_number = f"P{self.facility_id:03d}-{self.pk:06d}"
            return super().save(update_fields=["patient_number"])
        return super().save(*args, **kwargs)


class LabRequest(models.Model):
    class Status(models.TextChoices):
        REQUESTED = "requested"
        SPECIMEN_RECEIVED = "specimen_received"
        SPECIMEN_REJECTED = "specimen_rejected"
        RESULTED = "resulted"
        VALIDATED = "validated"
        CANCELLED = "cancelled"

    class Priority(models.TextChoices):
        ROUTINE = "routine"
        URGENT = "urgent"

    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="lab_requests")
    patient = models.ForeignKey(Patient, on_delete=models.PROTECT, related_name="lab_requests")
    test_name = models.CharField(max_length=150)
    priority = models.CharField(max_length=10, choices=Priority.choices, default=Priority.ROUTINE)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.REQUESTED)
    requested_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]

    @property
    def request_number(self):
        return f"LR-{self.pk}"


class Specimen(models.Model):
    class Status(models.TextChoices):
        RECEIVED = "received"
        REJECTED = "rejected"

    request = models.OneToOneField(LabRequest, on_delete=models.CASCADE, related_name="specimen")
    specimen_type = models.CharField(max_length=80)
    collected_at = models.DateTimeField()
    status = models.CharField(max_length=10, choices=Status.choices)
    rejection_reason = models.CharField(max_length=150, blank=True)
    recorded_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")


class LabResult(models.Model):
    request = models.OneToOneField(LabRequest, on_delete=models.CASCADE, related_name="result")
    value = models.CharField(max_length=150)
    unit = models.CharField(max_length=30, blank=True)
    reference_range = models.CharField(max_length=80, blank=True)
    notes = models.CharField(max_length=255, blank=True)
    recorded_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    recorded_at = models.DateTimeField(auto_now=True)
    validated_by = models.ForeignKey(User, on_delete=models.PROTECT, null=True,
                                     blank=True, related_name="+")
    validated_at = models.DateTimeField(null=True, blank=True)
