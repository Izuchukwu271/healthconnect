from django.db import models

from core.models import Facility, User


class Disease(models.Model):
    """Reference data (FR-SUR-01). Managed by the public-health authority."""

    name = models.CharField(max_length=120, unique=True)
    code = models.CharField(max_length=20, unique=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class DiseaseReport(models.Model):
    class Status(models.TextChoices):
        SUBMITTED = "submitted"
        ACCEPTED = "accepted"     # counted in analysis
        RETURNED = "returned"     # needs correction

    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="disease_reports")
    disease = models.ForeignKey(Disease, on_delete=models.PROTECT, related_name="reports")
    report_date = models.DateField()
    case_count = models.PositiveIntegerField()
    area = models.CharField(max_length=100)       # copied from the facility at submission
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.SUBMITTED)
    review_note = models.CharField(max_length=255, blank=True)
    submitted_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-report_date", "-id"]
        constraints = [models.UniqueConstraint(
            fields=["facility", "disease", "report_date"], name="one_report_per_day")]


class ReportEvent(models.Model):
    """Auditable review/correction history (FR-SUR-03)."""

    report = models.ForeignKey(DiseaseReport, on_delete=models.CASCADE, related_name="events")
    actor = models.ForeignKey(User, on_delete=models.PROTECT)
    event = models.CharField(max_length=40)
    note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]


class AlertThreshold(models.Model):
    """If accepted cases in an area within the window reach this level, raise a signal."""

    disease = models.OneToOneField(Disease, on_delete=models.CASCADE, related_name="threshold")
    threshold_cases = models.PositiveIntegerField()
    window_days = models.PositiveIntegerField(default=7)


class SurveillanceAlert(models.Model):
    class Status(models.TextChoices):
        OPEN = "open"
        UNDER_INVESTIGATION = "under_investigation"
        CLOSED = "closed"

    disease = models.ForeignKey(Disease, on_delete=models.PROTECT, related_name="alerts")
    area = models.CharField(max_length=100)
    observed_cases = models.PositiveIntegerField()
    threshold_cases = models.PositiveIntegerField()
    window_days = models.PositiveIntegerField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]


class Investigation(models.Model):
    class Outcome(models.TextChoices):
        FALSE_SIGNAL = "false_signal"
        MONITORING = "monitoring"
        ESCALATED = "escalated_to_authorities"

    alert = models.ForeignKey(SurveillanceAlert, on_delete=models.CASCADE,
                              related_name="investigations")
    investigator = models.ForeignKey(User, on_delete=models.PROTECT)
    findings = models.TextField()
    outcome = models.CharField(max_length=30, choices=Outcome.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
