from django.urls import path

from rbac.views import (
    AdminIssueActivationTokenView,
    AdminUserListCreateView,
    AdminUserLocationAssignView,
    AdminUserRoleAssignView,
    AdminUserRoleRevokeView,
    AdminUserStatusView,
    ModuleListView,
    RoleListView,
    SecurityAuditLogListView,
    StaffAccessRequestListCreateView,
    StaffAccessRequestReviewView,
)

urlpatterns = [
    path("modules/", ModuleListView.as_view(), name="rbac-modules"),
    path("roles/", RoleListView.as_view(), name="rbac-roles"),
    path("users/", AdminUserListCreateView.as_view(), name="rbac-users"),
    path("users/<int:pk>/status/", AdminUserStatusView.as_view(), name="rbac-user-status"),
    path("users/<int:pk>/activate-token/", AdminIssueActivationTokenView.as_view(), name="rbac-user-activate-token"),
    path("users/<int:pk>/roles/", AdminUserRoleAssignView.as_view(), name="rbac-user-roles"),
    path("users/<int:pk>/roles/revoke/", AdminUserRoleRevokeView.as_view(), name="rbac-user-role-revoke"),
    path("users/<int:pk>/locations/", AdminUserLocationAssignView.as_view(), name="rbac-user-locations"),
    path("staff-requests/", StaffAccessRequestListCreateView.as_view(), name="rbac-staff-requests"),
    path("staff-requests/<int:pk>/review/", StaffAccessRequestReviewView.as_view(), name="rbac-staff-request-review"),
    path("audit-logs/", SecurityAuditLogListView.as_view(), name="rbac-audit-logs"),
]
