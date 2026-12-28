"""Lab workflow rules. Notifications never contain names or test details (FR-PAT-08)."""
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from core.models import AuditLog
from billing import services as billing
from core.notifications import notify

from .models import LabRequest, LabResult, Specimen

S = LabRequest.Status


def audit(user, action, target):
    AuditLog.objects.create(facility=user.facility, actor=user, action=action, target=target)


def require_status(req, allowed, message):
    if req.status not in allowed:
        raise ValidationError(f"{message} (current status: {req.status}).")


@transaction.atomic
def create_request(user, patient, test_name, priority):
    price = billing.price_for(user.facility, test_name)   # FR-PAY-01: the configured price
    req = LabRequest.objects.create(
        facility=user.facility, patient=patient, test_name=test_name,
        priority=priority, requested_by=user)
    billing.create_bill(req, price)
    audit(user, "lab.requested", req.request_number)
    notify(user.facility, ["lab_personnel"], f"New {priority} lab request {req.request_number}")
    return req


@transaction.atomic
def record_specimen(req, user, accepted, specimen_type, collected_at, reason):
    require_status(req, [S.REQUESTED, S.SPECIMEN_REJECTED], "Specimen cannot be recorded now")
    if not billing.is_cleared(req):
        raise ValidationError("Payment is required first (or mark the request urgent).")
    if not accepted and not reason:
        raise ValidationError({"rejection_reason": "Give a reason when rejecting a specimen."})
    Specimen.objects.update_or_create(request=req, defaults={
        "specimen_type": specimen_type, "collected_at": collected_at or timezone.now(),
        "status": "received" if accepted else "rejected",
        "rejection_reason": "" if accepted else reason, "recorded_by": user})
    req.status = S.SPECIMEN_RECEIVED if accepted else S.SPECIMEN_REJECTED
    req.save(update_fields=["status"])
    audit(user, f"lab.specimen_{'received' if accepted else 'rejected'}", req.request_number)
    if not accepted:
        notify(req.facility, ["clinician"],
               f"Specimen for {req.request_number} was rejected: a new sample is needed")


@transaction.atomic
def record_result(req, user, value, unit, reference_range, notes):
    require_status(req, [S.SPECIMEN_RECEIVED, S.RESULTED], "A result cannot be recorded now")
    LabResult.objects.update_or_create(request=req, defaults={
        "value": value, "unit": unit, "reference_range": reference_range,
        "notes": notes, "recorded_by": user})
    req.status = S.RESULTED
    req.save(update_fields=["status"])
    audit(user, "lab.result_recorded", req.request_number)


@transaction.atomic
def validate_result(req, user):
    require_status(req, [S.RESULTED], "Only a recorded result can be validated")
    result = req.result
    result.validated_by, result.validated_at = user, timezone.now()
    result.save(update_fields=["validated_by", "validated_at"])
    req.status = S.VALIDATED
    req.save(update_fields=["status"])
    audit(user, "lab.result_validated", req.request_number)
    notify(req.facility, ["clinician"], f"Result for {req.request_number} is ready")


@transaction.atomic
def cancel(req, user):
    require_status(req, [S.REQUESTED, S.SPECIMEN_REJECTED], "Cannot cancel")
    req.status = S.CANCELLED
    req.save(update_fields=["status"])
    audit(user, "lab.cancelled", req.request_number)
