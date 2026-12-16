"""RBAC-protected CampusConnect institutional module endpoints for isolation enforcement."""

from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import UserRole


class NonCanteenModulePermission(permissions.BasePermission):
    """Explicitly deny Canteen and Mini-Canteen operators from non-canteen modules."""

    allowed_roles: set[str] = set()

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if user.is_any_canteen_operator:
            return False
        return user.role in self.allowed_roles or user.is_superuser


class AdministrationPermission(NonCanteenModulePermission):
    allowed_roles = {UserRole.MAIN_ADMIN}


class LostAndFoundPermission(NonCanteenModulePermission):
    allowed_roles = {
        UserRole.STUDENT,
        UserRole.STAFF,
        UserRole.MAIN_ADMIN,
        UserRole.SECURITY_OFFICER,
    }


class IncidentReportingPermission(NonCanteenModulePermission):
    allowed_roles = {
        UserRole.STUDENT,
        UserRole.STAFF,
        UserRole.MAIN_ADMIN,
        UserRole.SECURITY_OFFICER,
    }


class CampusNavigationPermission(NonCanteenModulePermission):
    allowed_roles = {
        UserRole.STUDENT,
        UserRole.STAFF,
        UserRole.MAIN_ADMIN,
        UserRole.SECURITY_OFFICER,
    }


class AnonymousFeedbackPermission(NonCanteenModulePermission):
    allowed_roles = {
        UserRole.STUDENT,
        UserRole.STAFF,
        UserRole.MAIN_ADMIN,
    }


class AdministrationOverviewView(APIView):
    permission_classes = [AdministrationPermission]

    def get(self, request):
        return Response({"module": "administration", "status": "ok"})


class LostAndFoundOverviewView(APIView):
    permission_classes = [LostAndFoundPermission]

    def get(self, request):
        return Response({"module": "lost_and_found", "status": "ok"})


class IncidentReportingOverviewView(APIView):
    permission_classes = [IncidentReportingPermission]

    def get(self, request):
        return Response({"module": "incident_reporting", "status": "ok"})


class CampusNavigationOverviewView(APIView):
    permission_classes = [CampusNavigationPermission]

    def get(self, request):
        return Response({"module": "campus_navigation", "status": "ok"})


class AnonymousFeedbackOverviewView(APIView):
    permission_classes = [AnonymousFeedbackPermission]

    def get(self, request):
        return Response({"module": "anonymous_feedback", "status": "ok"})
