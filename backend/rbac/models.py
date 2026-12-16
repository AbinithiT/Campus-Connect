"""Centralized PostgreSQL RBAC, Staff Access Request, Location Assignment, and Audit models."""

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


class Module(models.Model):
    """Operational CampusConnect modules (LOST_FOUND, CANTEEN, ROUTES)."""

    code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "modules"
        ordering = ["id"]

    def __str__(self) -> str:
        return f"{self.code} — {self.name}"


class Role(models.Model):
    """Account and operational roles mapped optionally to a CampusConnect module."""

    code = models.CharField(max_length=48, unique=True)
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    module = models.ForeignKey(
        Module,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="roles",
        help_text="Nullable for global account roles (STUDENT, GENERAL_STAFF, MAIN_ADMIN).",
    )
    is_system_role = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "roles"
        ordering = ["id"]
        indexes = [
            models.Index(fields=["code", "is_active"]),
        ]

    def __str__(self) -> str:
        return f"{self.code} ({self.name})"


class Permission(models.Model):
    """Granular permission scoped to a CampusConnect module."""

    module = models.ForeignKey(
        Module,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="permissions",
    )
    code = models.CharField(max_length=80, unique=True)
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)

    class Meta:
        db_table = "permissions"
        ordering = ["module_id", "code"]

    def __str__(self) -> str:
        return self.code


class RolePermission(models.Model):
    """Many-to-many join table assigning permissions to roles."""

    role = models.ForeignKey(
        Role,
        on_delete=models.CASCADE,
        related_name="role_permissions",
    )
    permission = models.ForeignKey(
        Permission,
        on_delete=models.CASCADE,
        related_name="role_permissions",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "role_permissions"
        constraints = [
            models.UniqueConstraint(
                fields=["role", "permission"],
                name="uniq_rbac_role_permission",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.role.code} -> {self.permission.code}"


class UserRoleAssignment(models.Model):
    """Administrator-controlled multi-role assignment with expiry and revocation history."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="role_assignments",
    )
    role = models.ForeignKey(
        Role,
        on_delete=models.PROTECT,
        related_name="user_assignments",
    )
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="granted_role_assignments",
    )
    assigned_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    revoked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="revoked_role_assignments",
    )

    class Meta:
        db_table = "user_role_assignments"
        ordering = ["-assigned_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "role"],
                condition=Q(is_active=True, revoked_at__isnull=True),
                name="uniq_active_user_role_assignment",
            ),
        ]
        indexes = [
            models.Index(fields=["user", "is_active", "expires_at"]),
        ]

    @property
    def is_currently_valid(self) -> bool:
        if not self.is_active or self.revoked_at is not None or not self.role.is_active:
            return False
        if self.expires_at is not None and self.expires_at <= timezone.now():
            return False
        return True

    def __str__(self) -> str:
        state = "Active" if self.is_currently_valid else "Inactive"
        return f"{self.user.email} -> {self.role.code} [{state}]"


class StaffAccessRequest(models.Model):
    """Pending staff registration and operational role access requests."""

    class RequestType(models.TextChoices):
        ACCOUNT_REGISTRATION = "ACCOUNT_REGISTRATION", "Staff Account Registration"
        ROLE_ACCESS = "ROLE_ACCESS", "Module Role Access Request"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="staff_access_requests",
    )
    request_type = models.CharField(
        max_length=32,
        choices=RequestType.choices,
        default=RequestType.ACCOUNT_REGISTRATION,
    )
    requested_module = models.ForeignKey(
        Module,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="access_requests",
    )
    requested_role = models.ForeignKey(
        Role,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="access_requests",
    )
    request_reason = models.TextField(blank=True)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reviewed_staff_requests",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    admin_remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "staff_access_requests"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.user.email} ({self.request_type} - {self.status})"


class UserLocationAssignment(models.Model):
    """Location-scoped operational access (e.g., Mini-Canteen Operator -> MCA or SNH)."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="location_assignments",
    )
    location = models.ForeignKey(
        "canteen.CanteenLocation",
        on_delete=models.PROTECT,
        related_name="user_location_assignments",
    )
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="granted_location_assignments",
    )
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "user_location_assignments"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "location"],
                condition=Q(is_active=True, revoked_at__isnull=True),
                name="uniq_active_user_location_assignment",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.user.email} @ {self.location.code}"


class AuditLog(models.Model):
    """Centralized immutable security, RBAC, and operational audit log."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="security_audit_logs",
    )
    action = models.CharField(max_length=80, db_index=True)
    module = models.ForeignKey(
        Module,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    object_type = models.CharField(max_length=80)
    object_id = models.CharField(max_length=80, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    timestamp = models.DateTimeField(default=timezone.now, db_index=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "audit_logs"
        ordering = ["-timestamp", "-id"]
        indexes = [
            models.Index(fields=["action", "timestamp"]),
            models.Index(fields=["object_type", "object_id"]),
        ]

    def __str__(self) -> str:
        actor = self.user.email if self.user else "SYSTEM"
        return f"[{self.timestamp:%Y-%m-%d %H:%M}] {actor}: {self.action}"


class AccountActivationToken(models.Model):
    """Hashed one-time activation token for administrator-created staff accounts."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="activation_tokens",
    )
    token_hash = models.CharField(max_length=128, unique=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="issued_activation_tokens",
    )
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "rbac_account_activation_tokens"
        ordering = ["-created_at"]

    @property
    def is_valid(self) -> bool:
        return self.used_at is None and self.expires_at > timezone.now()
