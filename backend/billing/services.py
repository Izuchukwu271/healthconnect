"""Billing and payment rules (FR-PAY-01 to 07)."""
import json
import re

from django.db import transaction
from rest_framework.exceptions import APIException, ValidationError

from core.models import AuditLog
from core.notifications import notify

from .models import Bill, LabTest, Payment
from .providers import ProviderError, get_provider, normalize

PHONE = re.compile(r"^(?:\+?237)?(6\d{8})$")


class ProviderUnavailable(APIException):
    status_code = 502
    default_detail = "The payment provider is not available right now. Try again shortly."


def audit(user, action, target):
    AuditLog.objects.create(facility=user.facility, actor=user, action=action, target=target)


# --- bills --------------------------------------------------------------
def price_for(facility, test_name):
    test = LabTest.objects.filter(facility=facility, name__iexact=test_name.strip()).first()
    if not test:
        raise ValidationError({"test_name": "This test is not in your price list. Add it first."})
    return test.price_xaf


def create_bill(request, amount):
    return Bill.objects.create(request=request, facility=request.facility, amount=amount)


def is_cleared(request):
    """May the laboratory process this request? Paid, or marked urgent (emergencies)."""
    bill = getattr(request, "bill", None)
    return bill is None or bill.status == Bill.Status.PAID or request.priority == "urgent"


# --- payments -----------------------------------------------------------
def mask(phone):
    return f"{phone[:6]}****{phone[-3:]}"


def start_payment(bill, user, method, operator="", phone=""):
    if bill.status == Bill.Status.PAID:
        raise ValidationError("This bill is already paid.")
    if bill.payments.filter(status=Payment.Status.PENDING).exists():
        raise ValidationError("A payment is already in progress. Check its status first.")
    if method == Payment.Method.CASH:
        return _cash(bill, user)
    match = PHONE.match(phone.replace(" ", ""))
    if not match:
        raise ValidationError({"phone": "Enter a Cameroon number such as 670000000."})
    if operator not in ("mtn", "orange"):
        raise ValidationError({"operator": "Choose mtn or orange."})
    number = "+237" + match.group(1)
    payment = Payment.objects.create(
        bill=bill, facility=bill.facility, method=method, operator=operator,
        payer_phone=mask(number), amount=bill.amount, created_by=user)
    try:  # the call to the external service happens outside any database transaction
        result = get_provider().initiate(payment, number, operator)
    except ProviderError as error:
        payment.status, payment.failure_reason = Payment.Status.FAILED, str(error)[:150]
        payment.save(update_fields=["status", "failure_reason", "updated_at"])
        audit(user, "payment.failed_to_start", payment.merchant_reference)
        raise ProviderUnavailable() from error
    payment.provider_reference = result["provider_reference"]
    payment.save(update_fields=["provider_reference", "updated_at"])
    audit(user, "payment.started", payment.merchant_reference)
    return payment


@transaction.atomic
def _cash(bill, user):
    payment = Payment.objects.create(
        bill=bill, facility=bill.facility, method=Payment.Method.CASH, amount=bill.amount,
        created_by=user)
    return settle(payment, "successful")


def settle(payment, outcome, reason=""):
    """Apply a final result exactly once (FR-PAY-04, FR-PAY-05)."""
    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(pk=payment.pk)
        if payment.status != Payment.Status.PENDING:
            return payment  # repeated callback: nothing more to do
        payment.status = outcome
        payment.failure_reason = reason
        bill = payment.bill
        request = bill.request
        if outcome == "successful":
            payment.receipt_number = f"RC-{payment.pk:06d}"
            bill.status = Bill.Status.PAID
            bill.save(update_fields=["status"])
            notify(payment.facility, ["lab_personnel"],
                   f"Bill for {request.request_number} was paid")
        else:
            notify(payment.facility, ["clinician"],
                   f"Payment for {request.request_number} did not go through")
        payment.save()
        audit(payment.created_by, f"payment.{outcome}", payment.merchant_reference)
    return payment


def reconcile(payment):
    """Ask the provider for the real status and apply it (never trust a message alone)."""
    if payment.status != Payment.Status.PENDING:
        return payment
    try:
        info = get_provider().fetch_status(payment)
    except ProviderError as error:
        raise ProviderUnavailable() from error
    outcome = normalize(info.get("status"))
    if outcome == "pending":
        return payment
    if outcome == "successful" and (info.get("amount") != payment.amount
                                    or info.get("currency") != "XAF"):
        audit(payment.created_by, "payment.amount_mismatch", payment.merchant_reference)
        return payment  # left pending for a human to look at
    return settle(payment, outcome, "" if outcome == "successful" else "Payment was not completed.")


def process_webhook(raw_body, signature):
    """FR-PAY-03: check the signature, then confirm with the provider before settling."""
    provider = get_provider()
    if not provider.verify_webhook(raw_body, signature):
        raise ValidationError("Invalid signature.")
    try:
        data = json.loads(raw_body).get("data", {})
    except (ValueError, AttributeError):
        raise ValidationError("Invalid payload.")
    refs = [r for r in (data.get("reference"), data.get("trxref")) if r]
    payment = Payment.objects.filter(provider_reference__in=refs).first() or \
        Payment.objects.filter(merchant_reference__in=refs).first()
    if payment:
        reconcile(payment)
    return payment  # unknown references are acknowledged silently
