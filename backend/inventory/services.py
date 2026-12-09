from django.db import transaction
from rest_framework.exceptions import ValidationError

from core.models import AuditLog

from .alerts import notify_low_stock
from .models import Batch, StockTransaction


@transaction.atomic
def move_stock(batch, kind, quantity, user):
    """Change a balance and record it together, or do neither (FR-ERP-08)."""
    # Lock the row so two users cannot issue the same stock at once.
    batch = Batch.objects.select_for_update().get(pk=batch.pk)
    if kind == StockTransaction.Kind.ISSUE:
        if quantity > batch.quantity:
            raise ValidationError(
                {"quantity": f"Only {batch.quantity} units are available."})
        batch.quantity -= quantity
    else:
        batch.quantity += quantity
    batch.save(update_fields=["quantity"])
    record = StockTransaction.objects.create(
        batch=batch, kind=kind, quantity=quantity,
        balance_after=batch.quantity, performed_by=user)
    AuditLog.objects.create(facility=user.facility, actor=user,
                            action=f"stock.{kind}", target=str(record.pk))
    if kind == StockTransaction.Kind.ISSUE:
        notify_low_stock(batch.medicine)
    return record
