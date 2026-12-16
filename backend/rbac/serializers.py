"""Serializers for RBAC administration, staff creation, role assignments, and audit logs."""

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers

from accounts.models import AccountCategory, AccountStatus, User, UserRole
from accounts.serializers import _generate_unique_username
from accounts.validators import validate_institutional_email
from canteen.models import CanteenLocation
from rbac.models import (
    AuditLog,
    Module,
    Permission,
    Role,
    StaffAccessRequest,
    UserLocationAssignment,
    UserRoleAssignment,
)
from rbac.services import (
    assign_role_to_user,
    issue_activation_token,
    log_security_event,
    sync_user_legacy_role_field,
)


class ModuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Module
        fields = ["id", "code", "name", "description", "is_active", "created_at"]


class PermissionSerializer(serializers.ModelSerializer):
    module_code = serializers.CharField(source="module.code", read_only=True, default=None)

    class Meta:
        model = Permission
        fields = ["id", "module", "module_code", "code", "name", "description"]


class RoleSerializer(serializers.ModelSerializer):
    module_code = serializers.CharField(source="module.code", read_only=True, default=None)
    module_name = serializers.CharField(source="module.name", read_only=True, default=None)
    permissions = serializers.SerializerMethodField()

    class Meta:
        model = Role
        fields = [
            "id",
            "code",
            "name",
            "description",
            "module",
            "module_code",
            "module_name",
            "is_system_role",
            "is_active",
            "permissions",
        ]

    def get_permissions(self, obj: Role) -> list[str]:
        return list(
            obj.role_permissions.select_related("permission").values_list(
                "permission__code", flat=True
            )
        )


class UserRoleAssignmentSerializer(serializers.ModelSerializer):
    role_code = serializers.CharField(source="role.code", read_only=True)
    role_name = serializers.CharField(source="role.name", read_only=True)
    module_code = serializers.CharField(source="role.module.code", read_only=True, default=None)
    assigned_by_email = serializers.CharField(
        source="assigned_by.email", read_only=True, default=None
    )
    is_currently_valid = serializers.BooleanField(read_only=True)

    class Meta:
        model = UserRoleAssignment
        fields = [
            "id",
            "role",
            "role_code",
            "role_name",
            "module_code",
            "assigned_by_email",
            "assigned_at",
            "expires_at",
            "is_active",
            "revoked_at",
            "is_currently_valid",
        ]


class UserLocationAssignmentSerializer(serializers.ModelSerializer):
    location_code = serializers.CharField(source="location.code", read_only=True)
    location_name = serializers.CharField(source="location.name", read_only=True)

    class Meta:
        model = UserLocationAssignment
        fields = [
            "id",
            "location",
            "location_code",
            "location_name",
            "is_active",
            "created_at",
            "revoked_at",
        ]


class AdminUserListSerializer(serializers.ModelSerializer):
    role_assignments = UserRoleAssignmentSerializer(many=True, read_only=True)
    location_assignments = UserLocationAssignmentSerializer(many=True, read_only=True)
    active_roles = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "full_name",
            "account_category",
            "account_status",
            "staff_id",
            "department",
            "designation",
            "contact_number",
            "is_active",
            "active_roles",
            "role_assignments",
            "location_assignments",
            "created_at",
        ]

    def get_active_roles(self, obj: User) -> list[str]:
        return sorted(obj.get_active_role_codes())


class AdminCreateStaffSerializer(serializers.Serializer):
    full_name = serializers.CharField(required=True, max_length=150, trim_whitespace=True)
    email = serializers.EmailField(required=True)
    staff_id = serializers.CharField(required=True, max_length=64, trim_whitespace=True)
    department = serializers.CharField(required=True, max_length=120, trim_whitespace=True)
    designation = serializers.CharField(required=True, max_length=120, trim_whitespace=True)
    contact_number = serializers.CharField(required=False, allow_blank=True, default="", max_length=24)
    role_codes = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        default=list,
    )
    expires_at = serializers.DateTimeField(required=False, allow_null=True)
    canteen_location_code = serializers.CharField(required=False, allow_blank=True, default="")
    activate_immediately = serializers.BooleanField(default=False)
    initial_password = serializers.CharField(required=False, allow_blank=True, write_only=True)

    def validate_email(self, value: str) -> str:
        try:
            cleaned = validate_institutional_email(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages[0]) from exc
        if User.objects.filter(email__iexact=cleaned).exists():
            raise serializers.ValidationError("Email is already registered.")
        return cleaned

    def validate_staff_id(self, value: str) -> str:
        cleaned = value.strip().upper()
        if User.objects.filter(staff_id__iexact=cleaned).exists():
            raise serializers.ValidationError("Staff ID is already registered.")
        return cleaned

    def validate_role_codes(self, codes: list[str]) -> list[str]:
        cleaned = [c.strip().upper() for c in codes if c.strip()]
        if "MAIN_ADMIN" in cleaned:
            raise serializers.ValidationError("Cannot assign MAIN_ADMIN via staff creation.")
        for code in cleaned:
            if not Role.objects.filter(code=code, is_active=True).exists():
                raise serializers.ValidationError(f"Invalid role code: {code}")
        return cleaned

    def validate(self, attrs):
        role_codes = attrs.get("role_codes", [])
        loc_code = (attrs.get("canteen_location_code") or "").strip().upper()
        if "MINI_CANTEEN_OPERATOR" in role_codes:
            if not loc_code:
                raise serializers.ValidationError(
                    {"canteen_location_code": "Mini-Canteen Operator requires an assigned mini-canteen (MCA or SNH)."}
                )
            loc = CanteenLocation.objects.filter(
                code=loc_code,
                location_type=CanteenLocation.LocationType.MINI,
                is_active=True,
            ).first()
            if loc is None:
                raise serializers.ValidationError(
                    {"canteen_location_code": "Selected mini-canteen location was not found."}
                )
            attrs["canteen_location"] = loc
        else:
            attrs["canteen_location"] = None

        if attrs.get("initial_password"):
            validate_password(attrs["initial_password"])
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        admin_user = self.context["request"].user
        email = validated_data["email"]
        role_codes = validated_data.get("role_codes", [])
        expires_at = validated_data.get("expires_at")
        canteen_location = validated_data.get("canteen_location")
        activate_immediately = validated_data.get("activate_immediately", False)
        initial_password = validated_data.get("initial_password")

        user = User(
            username=_generate_unique_username(email),
            email=email,
            full_name=validated_data["full_name"].strip(),
            staff_id=validated_data["staff_id"],
            department=validated_data["department"].strip(),
            designation=validated_data["designation"].strip(),
            contact_number=validated_data.get("contact_number", "").strip(),
            account_category=AccountCategory.STAFF,
            account_status=(
                AccountStatus.ACTIVE
                if (activate_immediately and initial_password)
                else AccountStatus.PENDING
            ),
            role=UserRole.STAFF,
            is_staff=False,
            is_superuser=False,
        )
        if initial_password:
            user.set_password(initial_password)
        else:
            user.set_unusable_password()
        user.save()

        # Assign base GENERAL_STAFF + any operational roles
        assign_role_to_user(user=user, role_code="GENERAL_STAFF", assigned_by=admin_user)
        for code in role_codes:
            if code != "GENERAL_STAFF":
                assign_role_to_user(
                    user=user,
                    role_code=code,
                    assigned_by=admin_user,
                    expires_at=expires_at,
                    request=self.context.get("request"),
                )

        if canteen_location is not None:
            UserLocationAssignment.objects.create(
                user=user,
                location=canteen_location,
                assigned_by=admin_user,
                is_active=True,
            )

        sync_user_legacy_role_field(user)

        activation_token = None
        if not (activate_immediately and initial_password):
            _, activation_token = issue_activation_token(user=user, created_by=admin_user)

        log_security_event(
            user=admin_user,
            action="ADMIN_STAFF_CREATED",
            object_type="User",
            object_id=user.id,
            metadata={
                "staff_email": user.email,
                "staff_id": user.staff_id,
                "assigned_roles": role_codes,
                "activation_token_issued": activation_token is not None,
            },
            request=self.context.get("request"),
        )
        return user, activation_token


class StaffAccessRequestSerializer(serializers.ModelSerializer):
    user_email = serializers.CharField(source="user.email", read_only=True)
    user_full_name = serializers.CharField(source="user.full_name", read_only=True)
    user_staff_id = serializers.CharField(source="user.staff_id", read_only=True)
    user_department = serializers.CharField(source="user.department", read_only=True)
    user_designation = serializers.CharField(source="user.designation", read_only=True)
    user_account_status = serializers.CharField(source="user.account_status", read_only=True)
    requested_module_code = serializers.CharField(
        source="requested_module.code", read_only=True, default=None
    )
    requested_role_code = serializers.CharField(
        source="requested_role.code", read_only=True, default=None
    )
    reviewed_by_email = serializers.CharField(
        source="reviewed_by.email", read_only=True, default=None
    )

    class Meta:
        model = StaffAccessRequest
        fields = [
            "id",
            "user",
            "user_email",
            "user_full_name",
            "user_staff_id",
            "user_department",
            "user_designation",
            "user_account_status",
            "request_type",
            "requested_module",
            "requested_module_code",
            "requested_role",
            "requested_role_code",
            "request_reason",
            "status",
            "reviewed_by_email",
            "reviewed_at",
            "admin_remarks",
            "created_at",
        ]


class AuditLogSerializer(serializers.ModelSerializer):
    user_email = serializers.CharField(source="user.email", read_only=True, default="SYSTEM")
    module_code = serializers.CharField(source="module.code", read_only=True, default=None)

    class Meta:
        model = AuditLog
        fields = [
            "id",
            "user_email",
            "action",
            "module_code",
            "object_type",
            "object_id",
            "ip_address",
            "timestamp",
            "metadata",
        ]
