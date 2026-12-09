from django.db import transaction
from rest_framework import serializers

from core.models import AuditLog

from .models import RecallAction, RecallActionEvent, RecallItem, RecallNotice


class RecallItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = RecallItem
        fields = ["id", "medicine_name", "form", "strength", "batch_number"]


class RecallNoticeSerializer(serializers.ModelSerializer):
    items = RecallItemSerializer(many=True, min_length=1)

    class Meta:
        model = RecallNotice
        fields = ["id", "reference_number", "source", "reason", "issued_date",
                  "status", "activated_at", "items"]
        read_only_fields = ["status", "activated_at"]

    @transaction.atomic
    def create(self, data):
        items = data.pop("items")
        request = self.context["request"]
        notice = RecallNotice.objects.create(
            issuer=request.user.facility, created_by=request.user, **data)
        RecallItem.objects.bulk_create([RecallItem(notice=notice, **i) for i in items])
        AuditLog.objects.create(facility=request.user.facility, actor=request.user,
                                action="recall.created", target=notice.reference_number)
        return notice


class EventSerializer(serializers.ModelSerializer):
    actor = serializers.CharField(source="actor.username", default=None)

    class Meta:
        model = RecallActionEvent
        fields = ["event", "note", "actor", "created_at"]


class RecallActionSerializer(serializers.ModelSerializer):
    reference_number = serializers.CharField(source="notice.reference_number")
    reason = serializers.CharField(source="notice.reason")
    facility_name = serializers.CharField(source="facility.name")
    events = EventSerializer(many=True, read_only=True)

    class Meta:
        model = RecallAction
        fields = ["id", "reference_number", "reason", "facility_name", "status",
                  "affected_quantity", "quarantined_quantity", "disposed_quantity",
                  "events"]


class RecordSerializer(serializers.Serializer):
    quarantined_quantity = serializers.IntegerField(min_value=0)
    disposed_quantity = serializers.IntegerField(min_value=0)
    note = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
