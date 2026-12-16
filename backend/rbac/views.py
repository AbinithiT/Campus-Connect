"""Administrator RBAC, Staff Approval, Role Assignment, and Security Audit Log API views."""

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import AccountCategory, AccountStatus, User
from canteen.models import CanteenLocation
from rbac.models import (
    AuditLog,
    Module,
    Role,
    StaffAccessRequest,
    UserLocationAssignment,
    UserRoleAssignment,
)
from rbac.permissions import IsActiveAuthenticated, IsMainAdministrator
from rbac.serializers import (
    AdminCreateStaffSerializer,
    AdminUserListSerializer,
    AuditLogSerializer,
    ModuleSerializer,
    RoleSerializer,
    StaffAccessRequestSerializer,
)
from rbac.services import (
    assign_role_to_user,
    issue_activation_token,
    log_security_event,
    sync_user_legacy_role_field,
)


class ModuleListView(generics.ListAPIView):
    serializer_class = ModuleSerializer
    permission_classes = [IsActiveAuthenticated]
    pagination_class = None
    queryset = Module.objects.filter(is_active=True).order_by("id")


class RoleListView(generics.ListAPIView):
    serializer_class = RoleSerializer
    permission_classes = [IsActiveAuthenticated]
    pagination_class = None
    queryset = Role.objects.select_related("module").prefetch_related("role_permissions__permission").filter(is_active=True)


class AdminUserListCreateView(APIView):
    """Main Administrator: list users or create a new staff account."""

    permission_classes = [IsMainAdministrator]

    def get(self, request):
        qs = (
            User.objects.prefetch_related(
                "role_assignments__role__module",
                "role_assignments__assigned_by",
                "location_assignments__location",
            )
            .all()
            .order_by("-created_at")
        )
        cat = request.query_params.get("account_category")
        if cat:
            qs = qs.filter(account_category=cat.upper())
        acc_status = request.query_params.get("account_status")
        if acc_status:
            qs = qs.filter(account_status=acc_status.upper())
        return Response(AdminUserListSerializer(qs, many=True).data)

    def post(self, request):
        serializer = AdminCreateStaffSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user, activation_token = serializer.save()
        data = {
            "user": AdminUserListSerializer(user).data,
            "activation_token": activation_token,
        }
        return Response(data, status=status.HTTP_201_CREATED)


class AdminIssueActivationTokenView(APIView):
    """Issue a new one-time activation token for a staff account (without plaintext passwords)."""

    permission_classes = [IsMainAdministrator]

    def post(self, request, pk: int):
        target_user = get_object_or_404(User, id=pk)
        if target_user.account_category != AccountCategory.STAFF:
            raise ValidationError({"user": "Activation tokens are issued for Staff accounts."})
        _, raw_token = issue_activation_token(user=target_user, created_by=request.user)
        log_security_event(
            user=request.user,
            action="ACTIVATION_TOKEN_ISSUED",
            object_type="User",
            object_id=target_user.id,
            metadata={"target_email": target_user.email},
            request=request,
        )
        return Response({"activation_token": raw_token}, status=status.HTTP_200_OK)


class AdminUserStatusView(APIView):
    """Main Administrator: suspend, reactivate, or update user account status."""

    permission_classes = [IsMainAdministrator]

    def patch(self, request, pk: int):
        target_user = get_object_or_404(User, id=pk)
        if target_user.id == request.user.id:
            raise PermissionDenied("Administrators cannot suspend or alter their own account status.")

        new_status = str(request.data.get("account_status", "")).upper()
        if new_status not in {AccountStatus.ACTIVE, AccountStatus.SUSPENDED, AccountStatus.REJECTED}:
            raise ValidationError({"account_status": "Must be ACTIVE, SUSPENDED, or REJECTED."})

        old_status = target_user.account_status
        target_user.account_status = new_status
        target_user.save(update_fields=["account_status", "updated_at"])

        log_security_event(
            user=request.user,
            action="USER_ACCOUNT_STATUS_CHANGED",
            object_type="User",
            object_id=target_user.id,
            metadata={
                "target_email": target_user.email,
                "old_status": old_status,
                "new_status": new_status,
            },
            request=request,
        )
        return Response(AdminUserListSerializer(target_user).data)


class AdminUserRoleAssignView(APIView):
    """Main Administrator: assign one or multiple roles to a user with optional expiration."""

    permission_classes = [IsMainAdministrator]

    @transaction.atomic
    def post(self, request, pk: int):
        target_user = get_object_or_404(User, id=pk)
        if target_user.id == request.user.id:
            raise PermissionDenied("Users cannot grant roles to themselves.")
        if target_user.account_status != AccountStatus.ACTIVE:
            raise ValidationError({"user": "Only ACTIVE accounts can be assigned operational roles."})

        role_codes = request.data.get("role_codes") or []
        if isinstance(role_codes, str):
            role_codes = [role_codes]
        role_codes = [str(c).strip().upper() for c in role_codes if str(c).strip()]
        if not role_codes:
            raise ValidationError({"role_codes": "Provide at least one role code."})
        if "MAIN_ADMIN" in role_codes:
            raise PermissionDenied("MAIN_ADMIN cannot be assigned through operational role APIs.")

        if target_user.account_category == AccountCategory.STUDENT:
            raise ValidationError({"user": "Operational staff roles cannot be assigned to Student accounts."})

        expires_at = request.data.get("expires_at")
        parsed_expiry = None
        if expires_at:
            from django.utils.dateparse import parse_datetime

            parsed_expiry = parse_datetime(str(expires_at))
            if parsed_expiry is None:
                raise ValidationError({"expires_at": "Invalid ISO datetime format."})
            if timezone.is_naive(parsed_expiry):
                parsed_expiry = timezone.make_aware(parsed_expiry, timezone.get_current_timezone())

        canteen_loc_code = str(request.data.get("canteen_location_code", "")).strip().upper()
        if "MINI_CANTEEN_OPERATOR" in role_codes:
            has_existing_loc = UserLocationAssignment.objects.filter(
                user=target_user, is_active=True, revoked_at__isnull=True
            ).exists()
            if not canteen_loc_code and not has_existing_loc and not target_user.assigned_canteen_location_id:
                raise ValidationError(
                    {"canteen_location_code": "Assign a mini-canteen location (MCA or SNH) for Mini-Canteen Operator."}
                )
            if canteen_loc_code:
                loc = CanteenLocation.objects.filter(
                    code=canteen_loc_code,
                    location_type=CanteenLocation.LocationType.MINI,
                    is_active=True,
                ).first()
                if loc is None:
                    raise ValidationError({"canteen_location_code": "Valid mini-canteen (MCA or SNH) required."})
                UserLocationAssignment.objects.filter(
                    user=target_user, is_active=True, revoked_at__isnull=True
                ).exclude(location=loc).update(is_active=False, revoked_at=timezone.now())
                UserLocationAssignment.objects.get_or_create(
                    user=target_user,
                    location=loc,
                    is_active=True,
                    revoked_at__isnull=True,
                    defaults={"assigned_by": request.user},
                )

        for code in role_codes:
            if not Role.objects.filter(code=code, is_active=True).exists():
                raise ValidationError({"role_codes": f"Role '{code}' not found."})
            assign_role_to_user(
                user=target_user,
                role_code=code,
                assigned_by=request.user,
                expires_at=parsed_expiry,
                request=request,
            )

        sync_user_legacy_role_field(target_user)
        return Response(AdminUserListSerializer(target_user).data, status=status.HTTP_200_OK)


class AdminUserRoleRevokeView(APIView):
    """Main Administrator: immediately revoke a role assignment."""

    permission_classes = [IsMainAdministrator]

    @transaction.atomic
    def post(self, request, pk: int):
        target_user = get_object_or_404(User, id=pk)
        if target_user.id == request.user.id:
            raise PermissionDenied("Administrators cannot revoke their own roles here.")

        role_code = str(request.data.get("role_code", "")).strip().upper()
        if not role_code:
            raise ValidationError({"role_code": "role_code is required."})

        now = timezone.now()
        assignments = UserRoleAssignment.objects.filter(
            user=target_user,
            role__code=role_code,
            is_active=True,
            revoked_at__isnull=True,
        )
        updated = assignments.update(is_active=False, revoked_at=now, revoked_by=request.user)
        if not updated and target_user.role != role_code:
            raise ValidationError({"role_code": "User does not hold an active assignment for this role."})

        if role_code == "MINI_CANTEEN_OPERATOR":
            UserLocationAssignment.objects.filter(
                user=target_user, is_active=True, revoked_at__isnull=True
            ).update(is_active=False, revoked_at=now)

        sync_user_legacy_role_field(target_user)
        log_security_event(
            user=request.user,
            action="ROLE_REVOKED",
            object_type="UserRoleAssignment",
            object_id=target_user.id,
            metadata={"target_email": target_user.email, "role_code": role_code},
            request=request,
        )
        return Response(AdminUserListSerializer(target_user).data, status=status.HTTP_200_OK)


class AdminUserLocationAssignView(APIView):
    """Main Administrator: assign or update canteen location scope for an operator."""

    permission_classes = [IsMainAdministrator]

    @transaction.atomic
    def post(self, request, pk: int):
        target_user = get_object_or_404(User, id=pk)
        loc_code = str(request.data.get("location_code", "")).strip().upper()
        location = CanteenLocation.objects.filter(code=loc_code, is_active=True).first()
        if location is None:
            raise ValidationError({"location_code": "Valid CanteenLocation code (MAIN, MCA, SNH) is required."})

        now = timezone.now()
        UserLocationAssignment.objects.filter(
            user=target_user, is_active=True, revoked_at__isnull=True
        ).update(is_active=False, revoked_at=now)

        UserLocationAssignment.objects.create(
            user=target_user,
            location=location,
            assigned_by=request.user,
            is_active=True,
        )
        sync_user_legacy_role_field(target_user)
        log_security_event(
            user=request.user,
            action="USER_LOCATION_ASSIGNED",
            object_type="UserLocationAssignment",
            object_id=target_user.id,
            module_code="CANTEEN",
            metadata={"target_email": target_user.email, "location_code": location.code},
            request=request,
        )
        return Response(AdminUserListSerializer(target_user).data, status=status.HTTP_200_OK)


class StaffAccessRequestListCreateView(APIView):
    """List pending/reviewed staff requests (Main Admin) or allow active General Staff to request a role."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        qs = StaffAccessRequest.objects.select_related(
            "user", "requested_module", "requested_role", "reviewed_by"
        ).all()
        if not request.user.is_main_admin:
            qs = qs.filter(user=request.user)
        status_param = request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param.upper())
        return Response(StaffAccessRequestSerializer(qs, many=True).data)

    def post(self, request):
        if request.user.account_category != AccountCategory.STAFF:
            raise PermissionDenied("Only Staff members can submit operational role requests.")

        role_code = str(request.data.get("requested_role_code", "")).strip().upper()
        if not role_code or role_code == "MAIN_ADMIN":
            raise ValidationError({"requested_role_code": "Valid operational role code is required."})

        role = Role.objects.select_related("module").filter(code=role_code, is_active=True).first()
        if role is None:
            raise ValidationError({"requested_role_code": "Requested role not found."})

        if StaffAccessRequest.objects.filter(
            user=request.user,
            requested_role=role,
            status=StaffAccessRequest.Status.PENDING,
        ).exists():
            raise ValidationError({"requested_role_code": "You already have a pending request for this role."})

        access_req = StaffAccessRequest.objects.create(
            user=request.user,
            request_type=StaffAccessRequest.RequestType.ROLE_ACCESS,
            requested_module=role.module,
            requested_role=role,
            request_reason=str(request.data.get("request_reason", "")),
            status=StaffAccessRequest.Status.PENDING,
        )
        log_security_event(
            user=request.user,
            action="STAFF_ROLE_REQUEST_SUBMITTED",
            object_type="StaffAccessRequest",
            object_id=access_req.id,
            module_code=role.module.code if role.module else None,
            metadata={"requested_role": role.code},
            request=request,
        )
        return Response(StaffAccessRequestSerializer(access_req).data, status=status.HTTP_201_CREATED)


class StaffAccessRequestReviewView(APIView):
    """Main Administrator approves or rejects a staff registration or role request."""

    permission_classes = [IsMainAdministrator]

    @transaction.atomic
    def post(self, request, pk: int):
        access_req = get_object_or_404(
            StaffAccessRequest.objects.select_for_update(of=("self",)).select_related(
                "user", "requested_role", "requested_module"
            ),
            id=pk,
        )
        if access_req.user_id == request.user.id:
            raise PermissionDenied("A staff member cannot approve or review their own request.")

        if access_req.status != StaffAccessRequest.Status.PENDING:
            raise ValidationError({"status": f"Request is already resolved ({access_req.status})."})

        decision = str(request.data.get("decision", "")).strip().upper()
        if decision not in ("APPROVE", "REJECT"):
            raise ValidationError({"decision": "Decision must be APPROVE or REJECT."})

        remarks = str(request.data.get("admin_remarks", ""))
        now = timezone.now()
        target_user = access_req.user

        access_req.reviewed_by = request.user
        access_req.reviewed_at = now
        access_req.admin_remarks = remarks

        if decision == "REJECT":
            access_req.status = StaffAccessRequest.Status.REJECTED
            access_req.save(update_fields=["status", "reviewed_by", "reviewed_at", "admin_remarks"])
            if (
                access_req.request_type == StaffAccessRequest.RequestType.ACCOUNT_REGISTRATION
                and target_user.account_status == AccountStatus.PENDING
            ):
                target_user.account_status = AccountStatus.REJECTED
                target_user.save(update_fields=["account_status", "updated_at"])

            log_security_event(
                user=request.user,
                action="STAFF_REQUEST_REJECTED",
                object_type="StaffAccessRequest",
                object_id=access_req.id,
                metadata={"target_email": target_user.email, "remarks": remarks},
                request=request,
            )
            return Response(StaffAccessRequestSerializer(access_req).data)

        # APPROVE
        access_req.status = StaffAccessRequest.Status.APPROVED
        access_req.save(update_fields=["status", "reviewed_by", "reviewed_at", "admin_remarks"])

        if target_user.account_status == AccountStatus.PENDING:
            target_user.account_status = AccountStatus.ACTIVE
            target_user.save(update_fields=["account_status", "updated_at"])

        assign_role_to_user(user=target_user, role_code="GENERAL_STAFF", assigned_by=request.user)

        # Operational roles are assigned separately unless administrator explicitly passes assign_requested_role=True
        assign_requested = bool(request.data.get("assign_requested_role", False))
        explicit_roles = request.data.get("role_codes") or []
        if assign_requested and access_req.requested_role and access_req.requested_role.code != "MAIN_ADMIN":
            explicit_roles = list(explicit_roles) + [access_req.requested_role.code]

        for code in explicit_roles:
            normalized = str(code).strip().upper()
            if normalized and normalized != "MAIN_ADMIN":
                assign_role_to_user(
                    user=target_user,
                    role_code=normalized,
                    assigned_by=request.user,
                    request=request,
                )

        sync_user_legacy_role_field(target_user)
        log_security_event(
            user=request.user,
            action="STAFF_REQUEST_APPROVED",
            object_type="StaffAccessRequest",
            object_id=access_req.id,
            metadata={
                "target_email": target_user.email,
                "assigned_roles": explicit_roles,
                "remarks": remarks,
            },
            request=request,
        )
        return Response(StaffAccessRequestSerializer(access_req).data)


class SecurityAuditLogListView(generics.ListAPIView):
    """Main Administrator: view centralized security and RBAC audit logs."""

    serializer_class = AuditLogSerializer
    permission_classes = [IsMainAdministrator]

    def get_queryset(self):
        qs = AuditLog.objects.select_related("user", "module").all()
        action = self.request.query_params.get("action")
        if action:
            qs = qs.filter(action__icontains=action.strip())
        module_code = self.request.query_params.get("module")
        if module_code:
            qs = qs.filter(module__code=module_code.strip().upper())
        return qs
