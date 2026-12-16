"""Role-Based Access Control (RBAC) permission classes for the Canteen & Payments module."""

from rest_framework import permissions

from accounts.models import AccountStatus


class IsCampusCustomer(permissions.BasePermission):
    """Allow active Students and General Staff to browse menu, manage cart, and order."""

    message = "Only active CampusConnect Students and Staff can perform ordering actions."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and user.account_status == AccountStatus.ACTIVE
            and user.can_place_canteen_order
        )


class IsMainCanteenOperator(permissions.BasePermission):
    """Allow only active Main Canteen Operators (explicitly assigned CANTEEN_OPERATOR role)."""

    message = "Only authorized Main Canteen Operators can perform this action."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and user.account_status == AccountStatus.ACTIVE
            and user.is_canteen_operator
        )


class IsMiniCanteenOperator(permissions.BasePermission):
    """Allow only active Mini-Canteen Operators with an assigned mini-canteen location."""

    message = "Only authorized Mini-Canteen Operators can perform this action."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and user.account_status == AccountStatus.ACTIVE
            and user.is_mini_canteen_operator
            and len(user.get_active_canteen_location_ids()) > 0
        )


class IsAnyCanteenOperator(permissions.BasePermission):
    """Allow active Main Canteen Operators or location-assigned Mini-Canteen Operators."""

    message = "Only authorized Canteen Portal operators can access this endpoint."

    def has_permission(self, request, view):
        user = request.user
        if (
            not user
            or not user.is_authenticated
            or not user.is_active
            or user.account_status != AccountStatus.ACTIVE
            or user.is_superuser
        ):
            return False
        if user.is_canteen_operator:
            return True
        if user.is_mini_canteen_operator:
            return len(user.get_active_canteen_location_ids()) > 0
        return False


def assert_operator_location_access(user, location_id: int) -> bool:
    """
    Main Canteen Operators can access Main Canteen and monitor mini-canteen orders for dispatch.
    Mini-Canteen Operators can ONLY access their assigned mini-canteen location(s).
    """
    if user.account_status != AccountStatus.ACTIVE or not user.is_active or user.is_superuser:
        return False
    if user.is_canteen_operator:
        return True
    if user.is_mini_canteen_operator:
        return location_id in user.get_active_canteen_location_ids()
    return False
