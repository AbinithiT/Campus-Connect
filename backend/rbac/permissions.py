"""Centralized deny-by-default RBAC permission classes for CampusConnect."""

from rest_framework import permissions

from accounts.models import AccountStatus


class IsActiveAuthenticated(permissions.BasePermission):
    """Ensure authenticated user is active and approved (blocks PENDING/SUSPENDED/REJECTED)."""

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and user.account_status == AccountStatus.ACTIVE
        )


class IsMainAdministrator(IsActiveAuthenticated):
    """Allow strictly Main Administrators."""

    message = "Main Administrator privileges are required for this action."

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        return request.user.is_main_admin


def require_module_roles(*role_codes: str):
    """Factory returning a DRF permission class requiring any of the given active RBAC roles."""

    class RoleRequiredPermission(IsActiveAuthenticated):
        message = "You do not have the required module role for this operation."

        def has_permission(self, request, view):
            if not super().has_permission(request, view):
                return False
            return request.user.has_any_role(*role_codes)

    return RoleRequiredPermission
