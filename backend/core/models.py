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
        ADMIN = "admin", "System Administrator"
        FACILITY_MANAGER = "facility_manager", "Facility Manager"
        INVENTORY_OFFICER = "inventory_officer", "Inventory Officer / Pharmacist"
        SAFETY_OFFICER = "safety_officer", "Drug Safety / Recall Officer"
        SURVEILLANCE_OFFICER = "surveillance_officer", "Surveillance Officer"
        CLINICIAN = "clinician", "Clinician"
        LAB_PERSONNEL = "lab_personnel", "Laboratory Personnel"
        AUDITOR = "auditor", "Auditor"
        
class AuditLog(models.Model):
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT)
    actor = models.ForeignKey(User, on_delete=models.PROTECT)
    action = models.CharField(max_length=100)
    target = models.CharField(max_length=150)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
