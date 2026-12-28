from rest_framework import serializers

from .models import Bill, LabTest, Payment


class LabTestSerializer(serializers.ModelSerializer):
    price_xaf = serializers.IntegerField(min_value=1, max_value=10_000_000)

    class Meta:
        model = LabTest
        fields = ["id", "name", "price_xaf"]

    def validate_name(self, value):
        same = LabTest.objects.filter(facility=self.context["request"].user.facility,
                                      name__iexact=value.strip())
        if self.instance:
            same = same.exclude(pk=self.instance.pk)
        if same.exists():
            raise serializers.ValidationError("This test is already in your price list.")
        return value.strip()


class PaymentSerializer(serializers.ModelSerializer):
    created_by = serializers.CharField(source="created_by.username")
    request_number = serializers.CharField(source="bill.request.request_number")

    class Meta:
        model = Payment
        fields = ["id", "bill", "request_number", "method", "operator", "payer_phone", "amount",
                  "status", "failure_reason", "receipt_number", "created_by", "created_at",
                  "updated_at"]


class BillSerializer(serializers.ModelSerializer):
    """Shows the request number and test, never the patient's name."""

    request_number = serializers.CharField(source="request.request_number")
    test_name = serializers.CharField(source="request.test_name")
    priority = serializers.CharField(source="request.priority")
    payments = PaymentSerializer(many=True, read_only=True)

    class Meta:
        model = Bill
        fields = ["id", "request_number", "test_name", "priority", "amount", "status",
                  "created_at", "payments"]


class PayInputSerializer(serializers.Serializer):
    method = serializers.ChoiceField(choices=Payment.Method.choices)
    operator = serializers.ChoiceField(choices=["mtn", "orange"], required=False, default="")
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True, default="")


class SimulateSerializer(serializers.Serializer):
    outcome = serializers.ChoiceField(choices=["successful", "failed"])
