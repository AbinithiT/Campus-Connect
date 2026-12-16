"""Audit logging and RBAC resolution services."""

import hashlib
import secrets
from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from rbac.models import (
    AccountActivationToken,
    AuditLog,
    Module,
    Role,
    UserLocationAssignment,
    UserRoleAssignment,
)


def get_client_ip(request) -> str | None:
    if request is None:
        return None
    forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def log_security_event(
    *,
    user,
    action: str,
    object_type: str,
    object_id="",
    module_code: str | None = None,
    metadata: dict | None = None,
    request=None,
) -> AuditLog:
    module = Module.objects.filter(code=module_code).first() if module_code else None
    return AuditLog.objects.create(
        user=user if getattr(user, "is_authenticated", False) else None,
        action=action,
        module=module,
        object_type=object_type,
        object_id=str(object_id) if object_id is not None else "",
        ip_address=get_client_ip(request),
        metadata=metadata or {},
    )


def hash_activation_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


@transaction.atomic
def issue_activation_token(*, user, created_by, ttl_hours: int = 24) -> tuple[AccountActivationToken, str]:
    """Generate an encrypted/hashed one-time activation token; raw token is never stored or logged."""
    AccountActivationToken.objects.filter(user=user, used_at__isnull=True).update(
        used_at=timezone.now()
    )
    raw_token = secrets.token_urlsafe(32)
    record = AccountActivationToken.objects.create(
        user=user,
        token_hash=hash_activation_token(raw_token),
        created_by=created_by,
        expires_at=timezone.now() + timedelta(hours=ttl_hours),
    )
    return record, raw_token


def assign_role_to_user(
    *,
    user,
    role_code: str,
    assigned_by=None,
    expires_at=None,
    request=None,
) -> UserRoleAssignment:
    role = Role.objects.get(code=role_code, is_active=True)
    now = timezone.now()
    existing = UserRoleAssignment.objects.filter(
        user=user,
        role=role,
        is_active=True,
        revoked_at__isnull=True,
    ).first()
    if existing:
        if expires_at is not None and existing.expires_at != expires_at:
            existing.expires_at = expires_at
            existing.save(update_fields=["expires_at"])
        return existing

    assignment = UserRoleAssignment.objects.create(
        user=user,
        role=role,
        assigned_by=assigned_by,
        assigned_at=now,
        expires_at=expires_at,
        is_active=True,
    )
    log_security_event(
        user=assigned_by or user,
        action="ROLE_ASSIGNED",
        object_type="UserRoleAssignment",
        object_id=assignment.id,
        module_code=role.module.code if role.module else None,
        metadata={
            "target_user_id": user.id,
            "target_user_email": user.email,
            "role_code": role.code,
            "expires_at": expires_at.isoformat() if expires_at else None,
        },
        request=request,
    )
    return assignment


def sync_user_legacy_role_field(user) -> None:
    """Keep legacy User.role aligned with active RBAC assignments for backward compatibility."""
    active_codes = set(
        UserRoleAssignment.objects.filter(
            user=user,
            is_active=True,
            revoked_at__isnull=True,
            role__is_active=True,
        )
        .filter(Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now()))
        .values_list("role__code", flat=True)
    )
    if user.account_category == "ADMINISTRATOR" or "MAIN_ADMIN" in active_codes:
        user.role = "MAIN_ADMIN"
    elif "CANTEEN_OPERATOR" in active_codes:
        user.role = "CANTEEN_OPERATOR"
    elif "MINI_CANTEEN_OPERATOR" in active_codes:
        user.role = "MINI_CANTEEN_OPERATOR"
    elif user.account_category == "STAFF":
        user.role = "STAFF"
    else:
        user.role = "STUDENT"

    active_loc = (
        UserLocationAssignment.objects.filter(
            user=user, is_active=True, revoked_at__isnull=True
        )
        .select_related("location")
        .first()
    )
    if active_loc:
        user.assigned_canteen_location = active_loc.location
    elif "MINI_CANTEEN_OPERATOR" not in active_codes and "CANTEEN_OPERATOR" not in active_codes:
        user.assigned_canteen_location = None

    user.save(update_fields=["role", "assigned_canteen_location", "updated_at"])
