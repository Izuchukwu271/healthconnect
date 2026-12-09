from django.db import models

from core.models import Facility, User


class RecallNotice(models.Model):
    """A recall issued by an authorized source (FR-SAF-01, FR-SAF-02)."""

    class Status(models.TextChoices):
        DRAFT = "draft"      # not actionable yet
        ACTIVE = "active"    # facilities must act
        CLOSED = "closed"    # every facility finished

    issuer = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="recalls_issued")
    reference_number = models.CharField(max_length=80, unique=True)
    source = models.CharField(max_length=150)          # issuing authority
    reason = models.TextField()
    issued_date = models.DateField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    created_by = models.ForeignKey(User, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    activated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-id"]


class RecallItem(models.Model):
    """An affected medicine batch (FR-SAF-03). Matched by name, form, strength, batch."""

    notice = models.ForeignKey(RecallNotice, on_delete=models.CASCADE, related_name="items")
    medicine_name = models.CharField(max_length=150)
    form = models.CharField(max_length=50)
    strength = models.CharField(max_length=50)
    batch_number = models.CharField(max_length=80)


class RecallAction(models.Model):
    """One facility's response to a notice (FR-SAF-04 to 07)."""

    class Status(models.TextChoices):
        PENDING = "pending"
        ACKNOWLEDGED = "acknowledged"
        COMPLETED = "completed"

    notice = models.ForeignKey(RecallNotice, on_delete=models.CASCADE, related_name="actions")
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="recall_actions")
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.PENDING)
    affected_quantity = models.PositiveIntegerField(default=0)
    quarantined_quantity = models.PositiveIntegerField(default=0)
    disposed_quantity = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-id"]
        constraints = [models.UniqueConstraint(
            fields=["notice", "facility"], name="one_action_per_facility")]


class RecallActionEvent(models.Model):
    """Permanent history of a facility's recall action (FR-SAF-07)."""

    action = models.ForeignKey(RecallAction, on_delete=models.CASCADE, related_name="events")
    actor = models.ForeignKey(User, on_delete=models.PROTECT, null=True)
    event = models.CharField(max_length=60)
    note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
