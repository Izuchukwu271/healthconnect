import uuid

from django.db import models

from core.models import Facility, User


def new_reference():
    return uuid.uuid4().hex


class LabTest(models.Model):
    """A test with the price this laboratory charges (FR-PAY-01)."""

    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="lab_tests")
    name = models.CharField(max_length=150)
    price_xaf = models.PositiveIntegerField()

    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["facility", "name"], name="unique_test")]


class Bill(models.Model):
    class Status(models.TextChoices):
        UNPAID = "unpaid"
        PAID = "paid"

    request = models.OneToOneField("patients.LabRequest", on_delete=models.PROTECT,
                                   related_name="bill")
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="bills")
    amount = models.PositiveIntegerField()  # XAF
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.UNPAID)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]


class Payment(models.Model):
    class Method(models.TextChoices):
        MOBILE_MONEY = "mobile_money"
        CASH = "cash"

    class Status(models.TextChoices):
        PENDING = "pending"
        SUCCESSFUL = "successful"
        FAILED = "failed"

    bill = models.ForeignKey(Bill, on_delete=models.PROTECT, related_name="payments")
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="payments")
    method = models.CharField(max_length=15, choices=Method.choices)
    operator = models.CharField(max_length=10, blank=True)           # mtn / orange
    payer_phone = models.CharField(max_length=20, blank=True)        # masked, e.g. +23767****000
    amount = models.PositiveIntegerField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    merchant_reference = models.CharField(max_length=40, unique=True, default=new_reference)
    provider_reference = models.CharField(max_length=80, blank=True)
    mock_outcome = models.CharField(max_length=12, blank=True)       # used only by the mock provider
    failure_reason = models.CharField(max_length=150, blank=True)
    receipt_number = models.CharField(max_length=20, unique=True, null=True, blank=True)
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-id"]
