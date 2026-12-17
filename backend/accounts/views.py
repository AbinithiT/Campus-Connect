"""Session-based authentication views for CampusConnect, Staff Registration, and Canteen Portal."""

from django.contrib.auth import authenticate, login, logout
from django.db import transaction
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import AccountCategory, AccountStatus, User
from accounts.serializers import (
    AccountActivateSerializer,
    LoginSerializer,
    SignupSerializer,
    StaffSelfRegisterSerializer,
    UserProfileSerializer,
)
from rbac.models import AccountActivationToken
from rbac.services import hash_activation_token, log_security_event


def _authenticate_college_email(request, email: str, password: str):
    """Look up user by official college email ID and verify password and account status."""
    candidate = (
        User.objects.select_related("assigned_canteen_location")
        .filter(email__iexact=email)
        .first()
    )
    if candidate is None:
        return None, None

    if not candidate.check_password(password):
        return None, None

    if candidate.account_status == AccountStatus.PENDING:
        return candidate, "Your staff registration is pending Main Administrator approval."
    if candidate.account_status == AccountStatus.REJECTED:
        return candidate, "Your account registration was rejected by the Main Administrator."
    if candidate.account_status == AccountStatus.SUSPENDED or not candidate.is_active:
        return candidate, "Your account is currently suspended. Contact the Main Administrator."

    authed = authenticate(request, username=candidate.username, password=password)
    return authed, None


class CSRFTokenView(APIView):
    """Issue a CSRF cookie for SPA session requests."""

    permission_classes = [permissions.AllowAny]

    @method_decorator(ensure_csrf_cookie)
    def get(self, request):
        return Response({"detail": "CSRF cookie set."}, status=status.HTTP_200_OK)


class CampusSignupView(APIView):
    """Student & Staff self-registration strictly restricted to official college email IDs."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = SignupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        login(request, user)
        log_security_event(
            user=user,
            action="USER_SIGNUP",
            object_type="User",
            object_id=user.id,
            metadata={"email": user.email, "account_category": user.account_category},
            request=request,
        )
        return Response(
            {"user": UserProfileSerializer(user).data},
            status=status.HTTP_201_CREATED,
        )


class StaffSelfRegisterView(APIView):
    """Dedicated Staff self-registration creating a PENDING account for administrator approval."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = StaffSelfRegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            {
                "detail": (
                    "Staff registration submitted. Your account is pending Main Administrator "
                    "approval before you can sign in."
                ),
                "user": {
                    "id": user.id,
                    "email": user.email,
                    "full_name": user.full_name,
                    "staff_id": user.staff_id,
                    "account_status": user.account_status,
                },
            },
            status=status.HTTP_201_CREATED,
        )


class AccountActivateView(APIView):
    """Activate an administrator-created staff account via hashed one-time token."""

    permission_classes = [permissions.AllowAny]

    @transaction.atomic
    def post(self, request):
        serializer = AccountActivateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        token_hash = hash_activation_token(serializer.validated_data["token"])
        token_record = (
            AccountActivationToken.objects.select_for_update()
            .select_related("user")
            .filter(token_hash=token_hash)
            .first()
        )
        if token_record is None or not token_record.is_valid:
            return Response(
                {"detail": "Activation link or token is invalid or has expired."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = token_record.user
        user.set_password(serializer.validated_data["password"])
        if user.account_status == AccountStatus.PENDING:
            user.account_status = AccountStatus.ACTIVE
        user.is_active = True
        user.save(update_fields=["password", "account_status", "is_active", "updated_at"])

        token_record.used_at = timezone.now()
        token_record.save(update_fields=["used_at"])

        log_security_event(
            user=user,
            action="STAFF_ACCOUNT_ACTIVATED",
            object_type="User",
            object_id=user.id,
            metadata={"email": user.email},
            request=request,
        )
        return Response(
            {"detail": "Account activated successfully. You may now sign in with your college email."},
            status=status.HTTP_200_OK,
        )


class CampusLoginView(APIView):
    """Common CampusConnect login endpoint requiring official college email ID."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user, status_error = _authenticate_college_email(
            request,
            serializer.validated_data["email"],
            serializer.validated_data["password"],
        )
        if status_error:
            log_security_event(
                user=user,
                action="LOGIN_BLOCKED_ACCOUNT_STATUS",
                object_type="User",
                object_id=user.id if user else "",
                metadata={"email": serializer.validated_data["email"], "reason": status_error},
                request=request,
            )
            return Response({"detail": status_error}, status=status.HTTP_403_FORBIDDEN)

        if user is None:
            return Response(
                {"detail": "Invalid college email ID or password."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        login(request, user)
        log_security_event(
            user=user,
            action="USER_LOGIN",
            object_type="User",
            object_id=user.id,
            metadata={"roles": sorted(user.get_active_role_codes())},
            request=request,
        )
        return Response(
            {"user": UserProfileSerializer(user).data},
            status=status.HTTP_200_OK,
        )


def _perform_category_portal_login(request, *, expected_category: str, audit_prefix: str, denied_message: str):
    """Shared credential + category validation helper for separate Student and Staff login portals."""
    serializer = LoginSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    user, status_error = _authenticate_college_email(
        request,
        serializer.validated_data["email"],
        serializer.validated_data["password"],
    )
    if status_error:
        log_security_event(
            user=user,
            action=f"{audit_prefix}_BLOCKED_STATUS",
            object_type="User",
            object_id=user.id if user else "",
            metadata={"email": serializer.validated_data["email"], "reason": status_error},
            request=request,
        )
        return Response({"detail": status_error}, status=status.HTTP_403_FORBIDDEN)

    if user is None:
        return Response(
            {"detail": "Invalid college email ID or password."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    if user.account_category != expected_category:
        log_security_event(
            user=user,
            action=f"{audit_prefix}_DENIED",
            object_type="User",
            object_id=user.id,
            metadata={"email": user.email, "account_category": user.account_category},
            request=request,
        )
        return Response({"detail": denied_message}, status=status.HTTP_403_FORBIDDEN)

    login(request, user)
    log_security_event(
        user=user,
        action=f"{audit_prefix}_SUCCESS",
        object_type="User",
        object_id=user.id,
        metadata={"roles": sorted(user.get_active_role_codes())},
        request=request,
    )
    return Response(
        {"user": UserProfileSerializer(user).data},
        status=status.HTTP_200_OK,
    )


class StudentPortalLoginView(APIView):
    """Dedicated Student Login endpoint rejecting Staff and Administrator accounts."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        return _perform_category_portal_login(
            request,
            expected_category=AccountCategory.STUDENT,
            audit_prefix="STUDENT_PORTAL_LOGIN",
            denied_message="This login form is for Student accounts only. Staff must use Staff Login.",
        )


class StaffPortalLoginView(APIView):
    """Dedicated Staff Login endpoint requiring approved STAFF category."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        return _perform_category_portal_login(
            request,
            expected_category=AccountCategory.STAFF,
            audit_prefix="STAFF_PORTAL_LOGIN",
            denied_message="This login form is for approved Staff accounts only. Students must use Student Login.",
        )


class CanteenPortalLoginView(APIView):
    """
    Dedicated Canteen Admin Portal login.
    Requires official college email ID and an active CANTEEN_OPERATOR or MINI_CANTEEN_OPERATOR role.
    """

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user, status_error = _authenticate_college_email(
            request,
            serializer.validated_data["email"],
            serializer.validated_data["password"],
        )
        if status_error:
            return Response({"detail": status_error}, status=status.HTTP_403_FORBIDDEN)

        if user is None:
            return Response(
                {"detail": "Invalid college email ID or password."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        if not user.is_any_canteen_operator:
            log_security_event(
                user=user,
                action="CANTEEN_PORTAL_LOGIN_DENIED",
                object_type="User",
                object_id=user.id,
                metadata={"email": user.email, "roles": sorted(user.get_active_role_codes())},
                request=request,
            )
            return Response(
                {"detail": "You are not authorized to access the Canteen Admin Portal."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if user.is_mini_canteen_operator and not user.get_active_canteen_location_ids():
            return Response(
                {"detail": "Mini-Canteen Operator has no assigned mini-canteen location."},
                status=status.HTTP_403_FORBIDDEN,
            )

        login(request, user)
        log_security_event(
            user=user,
            action="CANTEEN_PORTAL_LOGIN",
            object_type="User",
            object_id=user.id,
            module_code="CANTEEN",
            metadata={"roles": sorted(user.get_active_role_codes())},
            request=request,
        )
        return Response(
            {"user": UserProfileSerializer(user).data},
            status=status.HTTP_200_OK,
        )


class AdminPortalLoginView(APIView):
    """
    Dedicated Main Administrator Console login.
    Requires official college email ID and active MAIN_ADMIN privilege.
    """

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user, status_error = _authenticate_college_email(
            request,
            serializer.validated_data["email"],
            serializer.validated_data["password"],
        )
        if status_error:
            return Response({"detail": status_error}, status=status.HTTP_403_FORBIDDEN)

        if user is None:
            return Response(
                {"detail": "Invalid college email ID or password."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        if not user.is_main_admin:
            log_security_event(
                user=user,
                action="ADMIN_PORTAL_LOGIN_DENIED",
                object_type="User",
                object_id=user.id,
                metadata={"email": user.email, "roles": sorted(user.get_active_role_codes())},
                request=request,
            )
            return Response(
                {"detail": "You are not authorized to access the Main Administrator Console."},
                status=status.HTTP_403_FORBIDDEN,
            )

        login(request, user)
        log_security_event(
            user=user,
            action="ADMIN_PORTAL_LOGIN",
            object_type="User",
            object_id=user.id,
            metadata={"roles": sorted(user.get_active_role_codes())},
            request=request,
        )
        return Response(
            {"user": UserProfileSerializer(user).data},
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    """Terminate the current authenticated Django session."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        log_security_event(
            user=request.user,
            action="USER_LOGOUT",
            object_type="User",
            object_id=request.user.id,
            request=request,
        )
        logout(request)
        return Response({"detail": "Logged out successfully."}, status=status.HTTP_200_OK)


class CurrentUserView(APIView):
    """Return the currently authenticated user's profile and active RBAC permissions."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        if request.user.account_status != AccountStatus.ACTIVE:
            return Response(
                {"detail": "Account is not active."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return Response(
            {"user": UserProfileSerializer(request.user).data},
            status=status.HTTP_200_OK,
        )
