"""Shared notification service used by every module (FR-ERP-04)."""
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers
from rest_framework.response import Response

from .emailer import email_users
from .models import Notification, User
from .permissions import IsFacilityMember


def notify(facility, roles, message):
    """Notify the active users of one facility who hold one of the roles."""
    users = list(User.objects.filter(facility=facility, role__in=roles, is_active=True))
    Notification.objects.bulk_create(
        [Notification(recipient=user, message=message) for user in users])
    # Same text as the in-app notice: it never contains patient or result details.
    email_users(users, "HealthConnect notification",
                f"{message}\n\nSign in to HealthConnect to see the details.")


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ["id", "message", "is_read", "created_at"]


class OwnNotifications:
    serializer_class = NotificationSerializer
    permission_classes = [IsFacilityMember]

    def get_queryset(self):
        # Each user sees only their own notifications.
        return Notification.objects.filter(recipient_id=self.request.user.id)


class NotificationListView(OwnNotifications, generics.ListAPIView):
    pass


class MarkReadView(OwnNotifications, generics.GenericAPIView):
    @extend_schema(request=None, responses=NotificationSerializer)
    def post(self, request, pk):
        notification = self.get_object()
        notification.is_read = True
        notification.save(update_fields=["is_read"])
        return Response(self.get_serializer(notification).data)
