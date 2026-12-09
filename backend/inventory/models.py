from django.db import models

from core.models import Facility, User


class Medicine(models.Model):
    """One entry in a facility's medicine catalogue (FR-INV-01)."""

    facility = models.ForeignKey(Facility, on_delete=models.PROTECT,
                                 related_name="medicines")
    name = models.CharField(max_length=150)
    form = models.CharField(max_length=50)       # tablet, syrup, injection
    strength = models.CharField(max_length=50)   # 500 mg
    # Alert when total stock falls to this level or below; 0 = no alert (FR-INV-08).
    minimum_stock = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["name", "id"]
        constraints = [models.UniqueConstraint(
            fields=["facility", "name", "form", "strength"], name="unique_medicine")]

    def __str__(self):
        return f"{self.name} {self.strength}"


class Batch(models.Model):
    """A production lot of a medicine (FR-INV-02)."""

    medicine = models.ForeignKey(Medicine, on_delete=models.PROTECT,
                                 related_name="batches")
    batch_number = models.CharField(max_length=80)
    expiry_date = models.DateField()
    # Changed only through stock transactions.
    quantity = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["expiry_date", "id"]
        constraints = [models.UniqueConstraint(
            fields=["medicine", "batch_number"], name="unique_batch")]


class StockTransaction(models.Model):
    """A permanent record of one stock movement (FR-INV-03, 04, 06)."""

    class Kind(models.TextChoices):
        RECEIPT = "receipt"
        ISSUE = "issue"

    batch = models.ForeignKey(Batch, on_delete=models.PROTECT,
                              related_name="transactions")
    kind = models.CharField(max_length=10, choices=Kind.choices)
    quantity = models.PositiveIntegerField()
    balance_after = models.PositiveIntegerField()
    performed_by = models.ForeignKey(User, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
