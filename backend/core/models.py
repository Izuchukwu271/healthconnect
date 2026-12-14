from django.contrib.auth.models import AbstractUser
from django.db import models


class Facility(models.Model):
    """A tenant: one hospital, pharmacy or laboratory."""

    class Kind(models.TextChoices):
        HOSPITAL = "hospital"
        PHARMACY = "pharmacy"
        LABORATORY = "laboratory"
        # Created by a platform administrator only, never by self-registration.
        REGULATOR = "regulator"

    name = models.CharField(max_length=150, unique=True)
    kind = models.CharField(max_length=20, choices=Kind.choices)
    created_at = models.DateTimeField(auto_now_add=True)
    # Batches expiring within this many days are flagged (FR-INV-07).
    expiry_warning_days = models.PositiveIntegerField(default=90)
    # Access policy: may other facilities see this facility's stock levels? (FR-INV-09)
    share_availability = models.BooleanField(default=True)
    # Surveillance area (region/district) used to group disease reports.
    area = models.CharField(max_length=100, blank=True)

    def __str__(self):
        return self.name


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "System Administrator"
        FACILITY_MANAGER = "facility_manager", "Facility Manager"
        INVENTORY_OFFICER = "inventory_officer", "Inventory Officer / Pharmacist"
        SAFETY_OFFICER = "safety_officer", "Drug Safety / Recall Officer"
        SURVEILLANCE_OFFICER = "surveillance_officer", "Surveillance Officer"
        CLINICIAN = "clinician", "Clinician"
        LAB_PERSONNEL = "lab_personnel", "Laboratory Personnel"
        AUDITOR = "auditor", "Auditor"

    # Empty only for the platform superuser.
    facility = models.ForeignKey(Facility, null=True, blank=True,
                                 on_delete=models.PROTECT, related_name="users")
    role = models.CharField(max_length=20, choices=Role.choices, blank=True)


class AuditLog(models.Model):
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT)
    actor = models.ForeignKey(User, on_delete=models.PROTECT)
    action = models.CharField(max_length=100)
    target = models.CharField(max_length=150)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]


class Notification(models.Model):
    recipient = models.ForeignKey(User, on_delete=models.CASCADE,
                                  related_name="notifications")
    message = models.CharField(max_length=255)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]


class SecurityEvent(models.Model):
    """Login attempts (FR-ERP-05). Never stores passwords."""

    class Event(models.TextChoices):
        LOGIN_SUCCESS = "login_success"
        LOGIN_FAILED = "login_failed"

    event = models.CharField(max_length=20, choices=Event.choices)
    username = models.CharField(max_length=150)
    facility = models.ForeignKey(Facility, null=True, blank=True, on_delete=models.SET_NULL)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
