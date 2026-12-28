from rest_framework import serializers

from core.models import Facility

from .models import Batch, Medicine, StockTransaction


class MedicineSerializer(serializers.ModelSerializer):
    class Meta:
        model = Medicine
        fields = ["id", "name", "form", "strength", "minimum_stock"]

    def validate(self, attrs):
        values = {}
        for field in ["name", "form", "strength"]:
            values[f"{field}__iexact"] = attrs.get(field, getattr(self.instance, field, None))
        same = Medicine.objects.filter(
            facility=self.context["request"].user.facility, **values)
        if self.instance:
            same = same.exclude(pk=self.instance.pk)
        if same.exists():
            raise serializers.ValidationError("This medicine is already in your catalogue.")
        return attrs


class BatchSerializer(serializers.ModelSerializer):
    medicine_name = serializers.CharField(source="medicine.name", read_only=True)

    class Meta:
        model = Batch
        fields = ["id", "medicine", "medicine_name", "batch_number", "expiry_date", "quantity"]
        read_only_fields = ["quantity"]
        validators = []  # uniqueness is checked below with a clearer message

    def validate_medicine(self, medicine):
        # Tenant isolation: another facility's medicine must not be usable.
        if medicine.facility_id != self.context["request"].user.facility_id:
            raise serializers.ValidationError("Medicine not found.")
        if (self.instance and self.instance.medicine_id != medicine.pk
                and self.instance.transactions.exists()):
            raise serializers.ValidationError("This batch already has stock history.")
        return medicine

    def validate(self, attrs):
        medicine = attrs.get("medicine", getattr(self.instance, "medicine", None))
        number = attrs.get("batch_number", getattr(self.instance, "batch_number", None))
        same = Batch.objects.filter(medicine=medicine, batch_number__iexact=number)
        if self.instance:
            same = same.exclude(pk=self.instance.pk)
        if same.exists():
            raise serializers.ValidationError("This batch is already registered.")
        return attrs


class StockTransactionSerializer(serializers.ModelSerializer):
    quantity = serializers.IntegerField(min_value=1, max_value=1_000_000)
    performed_by = serializers.CharField(source="performed_by.username", read_only=True)
    medicine_name = serializers.CharField(source="batch.medicine.name", read_only=True)
    batch_number = serializers.CharField(source="batch.batch_number", read_only=True)

    class Meta:
        model = StockTransaction
        fields = ["id", "batch", "medicine_name", "batch_number", "kind", "quantity",
                  "balance_after", "performed_by", "created_at"]
        read_only_fields = ["balance_after"]

    def validate_batch(self, batch):
        if batch.medicine.facility_id != self.context["request"].user.facility_id:
            raise serializers.ValidationError("Batch not found.")
        return batch


class InventorySettingsSerializer(serializers.ModelSerializer):
    expiry_warning_days = serializers.IntegerField(min_value=1, max_value=730)

    class Meta:
        model = Facility
        fields = ["expiry_warning_days", "share_availability"]
