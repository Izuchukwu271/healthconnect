from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from core.models import AuditLog
from core.notifications import notify
from inventory.models import Batch

from .models import RecallAction, RecallActionEvent, RecallNotice

FACILITY_ROLES = ["safety_officer", "inventory_officer", "facility_manager"]
ISSUER_ROLES = ["safety_officer", "admin"]


def matching_batches(notice):
    """Batches in any facility that match the notice's items (FR-SAF-04)."""
    found = Batch.objects.none()
    for item in notice.items.all():
        found = found | Batch.objects.filter(
            medicine__name__iexact=item.medicine_name, medicine__form__iexact=item.form,
            medicine__strength__iexact=item.strength, batch_number__iexact=item.batch_number)
    return found.select_related("medicine__facility")


@transaction.atomic
def activate(notice, user):
    notice = RecallNotice.objects.select_for_update().get(pk=notice.pk)
    if notice.status != RecallNotice.Status.DRAFT:
        raise ValidationError("Only a draft notice can be activated.")
    if not notice.items.exists():
        raise ValidationError("Add at least one affected batch first.")
    totals = {}
    for batch in matching_batches(notice):
        facility = batch.medicine.facility
        totals[facility] = totals.get(facility, 0) + batch.quantity
    for facility, quantity in totals.items():
        action = RecallAction.objects.create(
            notice=notice, facility=facility, affected_quantity=quantity)
        RecallActionEvent.objects.create(action=action, actor=user, event="notified")
        notify(facility, FACILITY_ROLES,
               f"Recall {notice.reference_number}: action required "
               f"({quantity} units affected)")
    notice.status = RecallNotice.Status.ACTIVE
    notice.activated_at = timezone.now()
    notice.save(update_fields=["status", "activated_at"])
    AuditLog.objects.create(facility=user.facility, actor=user,
                            action="recall.activated", target=notice.reference_number)
    return len(totals)


def _log(action, user, event, note=""):
    RecallActionEvent.objects.create(action=action, actor=user, event=event, note=note)
    AuditLog.objects.create(facility=user.facility, actor=user,
                            action=f"recall.{event}", target=action.notice.reference_number)


@transaction.atomic
def acknowledge(action, user):
    if action.status != RecallAction.Status.PENDING:
        raise ValidationError("Already acknowledged.")
    action.status = RecallAction.Status.ACKNOWLEDGED
    action.save(update_fields=["status"])
    _log(action, user, "acknowledged")
    notify(action.notice.issuer, ISSUER_ROLES,
           f"{action.facility.name} acknowledged recall {action.notice.reference_number}")


@transaction.atomic
def record_quantities(action, user, quarantined, disposed, note=""):
    if action.status != RecallAction.Status.ACKNOWLEDGED:
        raise ValidationError("Acknowledge the recall first (and it must not be completed).")
    if not (disposed <= quarantined <= action.affected_quantity):
        raise ValidationError(
            "Quantities must satisfy: disposed <= quarantined <= affected "
            f"({action.affected_quantity}).")
    if quarantined < action.quarantined_quantity or disposed < action.disposed_quantity:
        raise ValidationError("Recorded quantities cannot be reduced.")
    action.quarantined_quantity, action.disposed_quantity = quarantined, disposed
    action.save(update_fields=["quarantined_quantity", "disposed_quantity"])
    _log(action, user, "quantities_recorded",
         f"quarantined={quarantined}, disposed={disposed}. {note}".strip())


@transaction.atomic
def complete(action, user):
    if action.status != RecallAction.Status.ACKNOWLEDGED:
        raise ValidationError("Only an acknowledged action can be completed.")
    action.status = RecallAction.Status.COMPLETED
    action.save(update_fields=["status"])
    _log(action, user, "completed")
    notice = action.notice
    notify(notice.issuer, ISSUER_ROLES,
           f"{action.facility.name} completed recall {notice.reference_number}")
    if not notice.actions.exclude(status=RecallAction.Status.COMPLETED).exists():
        notice.status = RecallNotice.Status.CLOSED
        notice.save(update_fields=["status"])
