from rest_framework.permissions import BasePermission


class IsFacilityMember(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return bool(user.is_authenticated and user.facility_id)


class IsAdminOrAuditor(IsFacilityMember):
    """Read access to audit records (SRS: Auditor / Compliance Reviewer)."""

    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.role in ("admin", "auditor")


class IsFacilityAdmin(IsFacilityMember):
    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.role == "admin"
