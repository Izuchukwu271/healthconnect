from django.contrib.auth.models import AbstractUser
from django.db import models


class Facility(models.Model):
    """A tenant: one hospital, pharmacy or laboratory."""

    class Kind(models.TextChoices):
        HOSPITAL = "hospital"
        PHARMACY = "pharmacy"
        LABORATORY = "laboratory"

    name = models.CharField(max_length=150, unique=True)
    kind = models.CharField(max_length=20, choices=Kind.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin"
        DOCTOR = "doctor"
        PHARMACIST = "pharmacist"
        LAB_TECH = "lab_tech"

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
