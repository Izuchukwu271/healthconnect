"""Expiry and low-stock detection (FR-INV-07, FR-INV-08)."""
from datetime import timedelta

from django.db.models import Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from core.notifications import notify

from .models import Batch, Medicine

ALERT_ROLES = ["inventory_officer", "facility_manager"]


def expiry_alerts(facility):
    today = timezone.localdate()
    limit = today + timedelta(days=facility.expiry_warning_days)
    batches = Batch.objects.filter(
        medicine__facility=facility, quantity__gt=0, expiry_date__lte=limit
    ).select_related("medicine").order_by("expiry_date")
    return [{
        "batch": b.pk, "medicine": b.medicine.name, "batch_number": b.batch_number,
        "expiry_date": b.expiry_date, "quantity": b.quantity,
        "status": "expired" if b.expiry_date < today else "expiring_soon",
        "days_left": (b.expiry_date - today).days,
    } for b in batches]


def low_stock_alerts(facility):
    medicines = Medicine.objects.filter(
        facility=facility, minimum_stock__gt=0
    ).annotate(total=Coalesce(Sum("batches__quantity"), 0))
    return [{"medicine": m.pk, "name": m.name, "total": m.total,
             "minimum_stock": m.minimum_stock}
            for m in medicines if m.total <= m.minimum_stock]


def notify_low_stock(medicine):
    """Called after an issue: tell officers if stock is now at or below minimum."""
    if medicine.minimum_stock <= 0:
        return
    total = medicine.batches.aggregate(t=Coalesce(Sum("quantity"), 0))["t"]
    if total <= medicine.minimum_stock:
        notify(medicine.facility, ALERT_ROLES,
               f"Low stock: {medicine.name} {medicine.strength} "
               f"({total} left, minimum {medicine.minimum_stock})")


def availability(user, term):
    """Non-expired stock of matching medicines in facilities that share (FR-INV-09).

    Only names and totals are exposed: never batches, users or transactions.
    """
    today = timezone.localdate()
    rows = (Batch.objects
            .filter(medicine__name__icontains=term, quantity__gt=0,
                    expiry_date__gte=today, medicine__facility__share_availability=True)
            .exclude(medicine__facility=user.facility)
            .values("medicine__facility__name", "medicine__facility__kind",
                    "medicine__name", "medicine__form", "medicine__strength")
            .annotate(available=Sum("quantity"))
            .order_by("medicine__name", "-available"))
    return [{"facility": r["medicine__facility__name"],
             "facility_kind": r["medicine__facility__kind"],
             "medicine": r["medicine__name"], "form": r["medicine__form"],
             "strength": r["medicine__strength"], "available": r["available"]}
            for r in rows]
