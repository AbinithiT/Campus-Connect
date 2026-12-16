"""Centralized custom user model and RBAC resolution for CampusConnect."""

from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from accounts.validators import validate_institutional_email


class AccountCategory(models.TextChoices):
    STUDENT = "STUDENT", "Student"
    STAFF = "STAFF", "Staff"
    ADMINISTRATOR = "ADMINISTRATOR", "Administrator"


class AccountStatus(models.TextChoices):
    PENDING = "PENDING", "Pending Approval"
    ACTIVE = "ACTIVE", "Active"
    REJECTED = "REJECTED", "Rejected"
    SUSPENDED = "SUSPENDED", "Suspended"


class UserRole(models.TextChoices):
    STUDENT = "STUDENT", "Student"
    STAFF = "STAFF", "Staff"
    MAIN_ADMIN = "MAIN_ADMIN", "Main Administrator"
    SECURITY_OFFICER = "SECURITY_OFFICER", "Security Officer"
    CANTEEN_OPERATOR = "CANTEEN_OPERATOR", "Canteen Operator"
    MINI_CANTEEN_OPERATOR = "MINI_CANTEEN_OPERATOR", "Mini-Canteen Operator"


CANTEEN_PORTAL_ROLES = {
    UserRole.CANTEEN_OPERATOR,
    UserRole.MINI_CANTEEN_OPERATOR,
}

CUSTOMER_ORDERING_ROLES = {
    UserRole.STUDENT,
    UserRole.STAFF,
}

NON_CANTEEN_ADMIN_ROLES = {
    UserRole.MAIN_ADMIN,
    UserRole.SECURITY_OFFICER,
}


class User(AbstractUser):
    """Centralized CampusConnect user supporting account categories and multi-role RBAC."""

    email = models.EmailField(unique=True, validators=[validate_institutional_email])
    full_name = models.CharField(max_length=150, blank=True)
    account_category = models.CharField(
        max_length=20,
        choices=AccountCategory.choices,
        default=AccountCategory.STUDENT,
        db_index=True,
    )
    account_status = models.CharField(
        max_length=20,
        choices=AccountStatus.choices,
        default=AccountStatus.ACTIVE,
        db_index=True,
    )
    staff_id = models.CharField(max_length=64, unique=True, null=True, blank=True)
    department = models.CharField(max_length=120, blank=True)
    designation = models.CharField(max_length=120, blank=True)
    contact_number = models.CharField(max_length=24, blank=True)
    role = models.CharField(
        max_length=32,
        choices=UserRole.choices,
        default=UserRole.STUDENT,
        db_index=True,
    )
    assigned_canteen_location = models.ForeignKey(
        "canteen.CanteenLocation",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="assigned_operators",
        help_text="Required for Mini-Canteen Operators; must point to an active mini-canteen.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "accounts_user"
        constraints = [
            models.CheckConstraint(
                condition=~(
                    Q(role__in=[UserRole.CANTEEN_OPERATOR, UserRole.MINI_CANTEEN_OPERATOR])
                    & Q(is_superuser=True)
                ),
                name="accounts_canteen_roles_never_superuser",
            ),
        ]
        indexes = [
            models.Index(fields=["role", "is_active"]),
            models.Index(fields=["account_category", "account_status"]),
        ]

    def save(self, *args, **kwargs):
        # Keep account_category aligned when legacy tests or creators specify role directly
        if self._state.adding:
            if self.role == UserRole.MAIN_ADMIN:
                self.account_category = AccountCategory.ADMINISTRATOR
            elif self.role in {UserRole.STAFF, UserRole.CANTEEN_OPERATOR, UserRole.MINI_CANTEEN_OPERATOR, UserRole.SECURITY_OFFICER}:
                if self.account_category == AccountCategory.STUDENT:
                    self.account_category = AccountCategory.STAFF
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        if self.email:
            self.email = validate_institutional_email(self.email)
        if self.role in CANTEEN_PORTAL_ROLES:
            if self.is_superuser or self.is_staff:
                raise ValidationError(
                    "Canteen operators cannot hold Django admin or superuser privileges."
                )

        if self.role == UserRole.MINI_CANTEEN_OPERATOR:
            if not self.assigned_canteen_location:
                raise ValidationError(
                    "Mini-Canteen Operator must have an assigned mini-canteen location."
                )
            if self.assigned_canteen_location.location_type != "MINI":
                raise ValidationError(
                    "Mini-Canteen Operator can only be assigned to a mini-canteen location."
                )
        elif self.role == UserRole.CANTEEN_OPERATOR and self.assigned_canteen_location:
            if self.assigned_canteen_location.location_type != "MAIN":
                raise ValidationError(
                    "Main Canteen Operator cannot be restricted to a mini-canteen."
                )

    def get_active_role_codes(self) -> set[str]:
        """Resolve all currently valid account and operational role codes (deny-by-default)."""
        if not self.is_active or self.account_status != AccountStatus.ACTIVE:
            return set()

        from rbac.models import UserRoleAssignment

        now = timezone.now()
        assigned_codes = set(
            UserRoleAssignment.objects.filter(
                user_id=self.id,
                is_active=True,
                revoked_at__isnull=True,
                role__is_active=True,
            )
            .filter(Q(expires_at__isnull=True) | Q(expires_at__gt=now))
            .values_list("role__code", flat=True)
        )

        # Account-level base roles (never grant operational roles automatically to GENERAL_STAFF)
        if self.account_category == AccountCategory.STUDENT or self.role == UserRole.STUDENT:
            assigned_codes.add("STUDENT")
        elif self.account_category == AccountCategory.STAFF or self.role == UserRole.STAFF:
            assigned_codes.add("GENERAL_STAFF")
        if self.account_category == AccountCategory.ADMINISTRATOR or self.role == UserRole.MAIN_ADMIN:
            assigned_codes.add("MAIN_ADMIN")

        # Backward compatibility for accounts provisioned directly with legacy canteen role
        if self.role in CANTEEN_PORTAL_ROLES:
            assigned_codes.add(self.role)

        return assigned_codes

    def has_role(self, role_code: str) -> bool:
        return role_code in self.get_active_role_codes()

    def has_any_role(self, *role_codes: str) -> bool:
        active = self.get_active_role_codes()
        return any(code in active for code in role_codes)

    def get_active_permission_codes(self) -> set[str]:
        """Resolve effective permissions from all active non-expired role assignments."""
        active_roles = self.get_active_role_codes()
        if not active_roles:
            return set()

        from rbac.models import RolePermission

        return set(
            RolePermission.objects.filter(
                role__code__in=active_roles,
                role__is_active=True,
            ).values_list("permission__code", flat=True)
        )

    def has_permission(self, permission_code: str) -> bool:
        if self.account_status != AccountStatus.ACTIVE or not self.is_active:
            return False
        if self.has_role("MAIN_ADMIN") or self.is_superuser:
            return True
        return permission_code in self.get_active_permission_codes()

    def get_active_canteen_location_ids(self) -> list[int]:
        """Return active canteen location IDs assigned to this operator."""
        from rbac.models import UserLocationAssignment

        loc_ids = list(
            UserLocationAssignment.objects.filter(
                user_id=self.id,
                is_active=True,
                revoked_at__isnull=True,
            ).values_list("location_id", flat=True)
        )
        if self.assigned_canteen_location_id and self.assigned_canteen_location_id not in loc_ids:
            loc_ids.append(self.assigned_canteen_location_id)
        return loc_ids

    @property
    def is_main_admin(self) -> bool:
        return (
            self.is_active
            and self.account_status == AccountStatus.ACTIVE
            and (self.has_role("MAIN_ADMIN") or self.is_superuser)
        )

    @property
    def is_canteen_operator(self) -> bool:
        return (
            self.is_active
            and self.account_status == AccountStatus.ACTIVE
            and self.has_role(UserRole.CANTEEN_OPERATOR)
            and not self.is_superuser
        )

    @property
    def is_mini_canteen_operator(self) -> bool:
        return (
            self.is_active
            and self.account_status == AccountStatus.ACTIVE
            and self.has_role(UserRole.MINI_CANTEEN_OPERATOR)
            and not self.is_superuser
        )

    @property
    def is_any_canteen_operator(self) -> bool:
        return self.is_canteen_operator or self.is_mini_canteen_operator

    @property
    def can_place_canteen_order(self) -> bool:
        if not self.is_active or self.account_status != AccountStatus.ACTIVE:
            return False
        active_roles = self.get_active_role_codes()
        return "STUDENT" in active_roles or "GENERAL_STAFF" in active_roles

    def __str__(self) -> str:
        return f"{self.email} ({self.account_category} / {self.account_status})"
