"""Audit logging utilities for sensitive Canteen & Payments actions."""

from canteen.models import CanteenAuditLog
from rbac.services import log_security_event


def get_client_ip(request) -> str | None:
    if request is None:
        return None
    forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def record_audit_log(
    *,
    actor,
    action: str,
    target_model: str,
    target_id,
    location=None,
    metadata: dict | None = None,
    request=None,
) -> CanteenAuditLog:
    entry = CanteenAuditLog.objects.create(
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        actor_role=getattr(actor, "role", "") if actor else "SYSTEM",
        action=action,
        target_model=target_model,
        target_id=str(target_id),
        location=location,
        metadata=metadata or {},
        ip_address=get_client_ip(request),
    )
    log_security_event(
        user=actor,
        action=action,
        object_type=target_model,
        object_id=target_id,
        module_code="CANTEEN",
        metadata=metadata or {},
        request=request,
    )
    return entry
