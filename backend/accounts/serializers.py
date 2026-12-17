"""Serializers for centralized CampusConnect authentication, registration, and RBAC profiles."""

import re

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from accounts.models import AccountCategory, AccountStatus, CUSTOMER_ORDERING_ROLES, User, UserRole
from accounts.validators import validate_institutional_email
from rbac.models import Module, Role, StaffAccessRequest
from rbac.services import log_security_event


class AssignedLocationSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    code = serializers.CharField()
    name = serializers.CharField()
    location_type = serializers.CharField()


class UserProfileSerializer(serializers.ModelSerializer):
    role_display = serializers.CharField(source="get_role_display", read_only=True)
    assigned_canteen_location = AssignedLocationSerializer(read_only=True)
    active_roles = serializers.SerializerMethodField()
    permissions = serializers.SerializerMethodField()
    assigned_locations = serializers.SerializerMethodField()
    portal_redirect = serializers.SerializerMethodField()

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
            "role",
            "role_display",
            "active_roles",
            "permissions",
            "assigned_canteen_location",
            "assigned_locations",
            "portal_redirect",
        ]
        read_only_fields = fields

    def get_active_roles(self, obj: User) -> list[str]:
        return sorted(obj.get_active_role_codes())

    def get_permissions(self, obj: User) -> list[str]:
        return sorted(obj.get_active_permission_codes())

    def get_assigned_locations(self, obj: User) -> list[dict]:
        from canteen.models import CanteenLocation

        loc_ids = obj.get_active_canteen_location_ids()
        if not loc_ids:
            return []
        return list(
            CanteenLocation.objects.filter(id__in=loc_ids).values(
                "id", "code", "name", "location_type"
            )
        )

    def get_portal_redirect(self, obj: User) -> str:
        active_roles = obj.get_active_role_codes()
        if "MAIN_ADMIN" in active_roles or obj.is_superuser:
            return "/admin-portal/dashboard"

        operational_roles = active_roles & {
            "LOST_FOUND_OFFICER",
            "CANTEEN_OPERATOR",
            "MINI_CANTEEN_OPERATOR",
            "ROUTE_MANAGER",
        }
        if operational_roles == {"CANTEEN_OPERATOR"}:
            return "/canteen-admin/dashboard"
        if operational_roles == {"MINI_CANTEEN_OPERATOR"}:
            return "/mini-canteen/dashboard"
        return "/workspace"


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField(required=False)
    identifier = serializers.CharField(required=False, allow_blank=False, trim_whitespace=True)
    password = serializers.CharField(required=True, write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        raw_email = (attrs.get("email") or attrs.get("identifier") or "").strip().lower()
        if not raw_email:
            raise serializers.ValidationError({"email": "Official college email ID is required."})
        try:
            validated_email = validate_institutional_email(raw_email)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"email": exc.messages[0]}) from exc

        if not attrs.get("password"):
            raise serializers.ValidationError({"password": "Password is required."})

        attrs["email"] = validated_email
        return attrs


def _generate_unique_username(email: str) -> str:
    local_part = email.split("@", 1)[0]
    base_username = re.sub(r"[^a-zA-Z0-9._-]", "_", local_part)[:120] or "kec_user"
    username = base_username
    counter = 1
    while User.objects.filter(username__iexact=username).exists():
        username = f"{base_username}_{counter}"
        counter += 1
    return username


class SignupSerializer(serializers.Serializer):
    """Student self-registration only; Staff must register via /api/auth/staff-register/ for admin approval."""

    email = serializers.EmailField(required=True)
    full_name = serializers.CharField(required=True, max_length=150, trim_whitespace=True)
    password = serializers.CharField(required=True, write_only=True, trim_whitespace=False)
    role = serializers.ChoiceField(
        choices=[(UserRole.STUDENT, "Student")],
        default=UserRole.STUDENT,
        required=False,
    )

    def validate_email(self, value: str) -> str:
        try:
            cleaned = validate_institutional_email(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages[0]) from exc
        if User.objects.filter(email__iexact=cleaned).exists():
            raise serializers.ValidationError("An account with this college email ID already exists.")
        return cleaned

    def validate_full_name(self, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise serializers.ValidationError("Full name must be at least 2 characters.")
        return cleaned

    def validate_role(self, value: str) -> str:
        if value != UserRole.STUDENT:
            raise serializers.ValidationError(
                "Staff accounts must register through Staff Registration for administrator approval."
            )
        return value

    def validate_password(self, value: str) -> str:
        validate_password(value)
        return value

    def create(self, validated_data):
        email = validated_data["email"]
        return User.objects.create_user(
            username=_generate_unique_username(email),
            email=email,
            full_name=validated_data["full_name"],
            password=validated_data["password"],
            role=UserRole.STUDENT,
            account_category=AccountCategory.STUDENT,
            account_status=AccountStatus.ACTIVE,
            is_staff=False,
            is_superuser=False,
        )


class StaffSelfRegisterSerializer(serializers.Serializer):
    """Pending staff self-registration requiring Main Administrator approval."""

    full_name = serializers.CharField(required=True, max_length=150, trim_whitespace=True)
    email = serializers.EmailField(required=True)
    staff_id = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, max_length=64, trim_whitespace=True, default=None
    )
    department = serializers.CharField(required=True, max_length=120, trim_whitespace=True)
    designation = serializers.CharField(
        required=False, allow_blank=True, max_length=120, trim_whitespace=True, default=""
    )
    contact_number = serializers.CharField(required=True, max_length=24, trim_whitespace=True)
    password = serializers.CharField(required=True, write_only=True, trim_whitespace=False)
    confirm_password = serializers.CharField(required=True, write_only=True, trim_whitespace=False)
    requested_module_code = serializers.CharField(required=False, allow_blank=True)
    requested_role_code = serializers.CharField(required=False, allow_blank=True)
    request_reason = serializers.CharField(required=False, allow_blank=True, default="")

    def validate_email(self, value: str) -> str:
        try:
            cleaned = validate_institutional_email(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages[0]) from exc
        if User.objects.filter(email__iexact=cleaned).exists():
            raise serializers.ValidationError("An account with this college email ID already exists.")
        return cleaned

    def validate_staff_id(self, value):
        if value is None:
            return None
        cleaned = str(value).strip().upper()
        if not cleaned:
            return None
        if len(cleaned) < 2:
            raise serializers.ValidationError("Valid Staff ID must be at least 2 characters.")
        if User.objects.filter(staff_id__iexact=cleaned).exists():
            raise serializers.ValidationError("This Staff ID is already registered.")
        return cleaned

    def validate(self, attrs):
        if attrs["password"] != attrs["confirm_password"]:
            raise serializers.ValidationError({"confirm_password": "Passwords do not match."})
        validate_password(attrs["password"])

        mod_code = (attrs.get("requested_module_code") or "").strip().upper()
        role_code = (attrs.get("requested_role_code") or "").strip().upper()

        requested_module = None
        requested_role = None
        if mod_code:
            requested_module = Module.objects.filter(code=mod_code, is_active=True).first()
            if requested_module is None:
                raise serializers.ValidationError({"requested_module_code": "Invalid module code."})
        if role_code:
            if role_code == "MAIN_ADMIN":
                raise serializers.ValidationError({"requested_role_code": "Cannot request MAIN_ADMIN role."})
            requested_role = Role.objects.filter(code=role_code, is_active=True).first()
            if requested_role is None:
                raise serializers.ValidationError({"requested_role_code": "Invalid role code."})
            if requested_module and requested_role.module_id and requested_role.module_id != requested_module.id:
                raise serializers.ValidationError({"requested_role_code": "Role does not belong to selected module."})
            if requested_role.module and requested_module is None:
                requested_module = requested_role.module

        attrs["requested_module"] = requested_module
        attrs["requested_role"] = requested_role
        return attrs

    def create(self, validated_data):
        email = validated_data["email"]
        user = User.objects.create_user(
            username=_generate_unique_username(email),
            email=email,
            full_name=validated_data["full_name"].strip(),
            staff_id=validated_data.get("staff_id") or None,
            department=validated_data["department"].strip(),
            designation=(validated_data.get("designation") or "").strip(),
            contact_number=validated_data["contact_number"].strip(),
            password=validated_data["password"],
            role=UserRole.STAFF,
            account_category=AccountCategory.STAFF,
            account_status=AccountStatus.PENDING,
            is_staff=False,
            is_superuser=False,
        )
        StaffAccessRequest.objects.create(
            user=user,
            request_type=StaffAccessRequest.RequestType.ACCOUNT_REGISTRATION,
            requested_module=validated_data.get("requested_module"),
            requested_role=validated_data.get("requested_role"),
            request_reason=validated_data.get("request_reason", ""),
            status=StaffAccessRequest.Status.PENDING,
        )
        log_security_event(
            user=user,
            action="STAFF_SELF_REGISTERED",
            object_type="User",
            object_id=user.id,
            metadata={"email": user.email, "staff_id": user.staff_id},
        )
        return user


class AccountActivateSerializer(serializers.Serializer):
    token = serializers.CharField(required=True, trim_whitespace=True)
    password = serializers.CharField(required=True, write_only=True, trim_whitespace=False)
    confirm_password = serializers.CharField(required=True, write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        if attrs["password"] != attrs["confirm_password"]:
            raise serializers.ValidationError({"confirm_password": "Passwords do not match."})
        validate_password(attrs["password"])
        return attrs
