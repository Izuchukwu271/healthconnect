from rest_framework.permissions import BasePermission


class IsFacilityMember(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return bool(user.is_authenticated and user.facility_id)


class IsFacilityAdmin(IsFacilityMember):
    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.role == "admin"
