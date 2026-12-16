"""Service layer for dispatch batches, collection PIN verification, and partial fulfilment."""

from datetime import datetime, time, timedelta
from decimal import Decimal
import uuid
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from accounts.models import UserRole
from canteen.audit import record_audit_log
from canteen.models import (
    CanteenLocation,
    Collection,
    DispatchBatch,
    DispatchBatchItem,
    FulfilmentRequest,
    Order,
    OrderItem,
    Refund,
)
from canteen.permissions import assert_operator_location_access
from canteen.security import verify_collection_pin_hash
from canteen.services.payments import create_refund

IST = ZoneInfo("Asia/Kolkata")


def _default_scheduled_arrival_dt(location: CanteenLocation) -> datetime:
    now_ist = timezone.now().astimezone(IST)
    arrival_t = location.scheduled_arrival_time or time(12, 30, 0)
    return timezone.make_aware(datetime.combine(now_ist.date(), arrival_t), IST)


@transaction.atomic
def create_dispatch_batch(
    *,
    target_location: CanteenLocation,
    order_ids: list[int],
    created_by,
    scheduled_arrival_at: datetime | None = None,
    notes: str = "",
    request=None,
) -> DispatchBatch:
    """Create a FREE dispatch batch for MCA or SNH mini-canteen orders."""
    if target_location.location_type != CanteenLocation.LocationType.MINI:
        raise ValidationError({"target_location": "Dispatch batches can only target mini-canteens."})
    if not order_ids:
        raise ValidationError({"order_ids": "Select at least one order for dispatch."})

    unique_order_ids = list(dict.fromkeys(order_ids))
    orders = list(
        Order.objects.select_for_update()
        .select_related("location")
        .filter(id__in=unique_order_ids)
    )
    if len(orders) != len(unique_order_ids):
        raise ValidationError({"order_ids": "One or more selected orders do not exist."})

    eligible_statuses = {Order.OrderStatus.CONFIRMED, Order.OrderStatus.PREPARING}
    for order in orders:
        if order.location_id != target_location.id:
            raise ValidationError(
                {
                    "order_ids": (
                        f"Order {order.order_number} belongs to {order.location.name}, "
                        f"not {target_location.name}."
                    )
                }
            )
        if order.status not in eligible_statuses:
            raise ValidationError(
                {
                    "order_ids": (
                        f"Order {order.order_number} cannot be dispatched from status '{order.status}'."
                    )
                }
            )
        if DispatchBatchItem.objects.filter(order=order, is_active=True).exists():
            raise ValidationError(
                {
                    "order_ids": (
                        f"Order {order.order_number} is already assigned to an active dispatch batch."
                    )
                }
            )

    batch_code = f"CC-BATCH-{target_location.code}-{uuid.uuid4().hex[:6].upper()}"
    batch = DispatchBatch.objects.create(
        batch_code=batch_code,
        target_location=target_location,
        scheduled_arrival_at=scheduled_arrival_at or _default_scheduled_arrival_dt(target_location),
        status=DispatchBatch.BatchStatus.DRAFT,
        delivery_fee=Decimal("0.00"),
        created_by=created_by,
        notes=notes,
    )

    try:
        DispatchBatchItem.objects.bulk_create(
            [DispatchBatchItem(batch=batch, order=order, is_active=True) for order in orders]
        )
    except IntegrityError as exc:
        raise ValidationError(
            {"order_ids": "An order cannot be assigned to multiple active dispatch batches."}
        ) from exc

    record_audit_log(
        actor=created_by,
        action="DISPATCH_BATCH_CREATED",
        target_model="DispatchBatch",
        target_id=batch.id,
        location=target_location,
        metadata={
            "batch_code": batch.batch_code,
            "order_numbers": [o.order_number for o in orders],
            "delivery_fee": "0.00",
        },
        request=request,
    )
    return batch


@transaction.atomic
def mark_batch_dispatched(*, batch_id: int, operator, request=None) -> DispatchBatch:
    batch = DispatchBatch.objects.select_for_update().select_related("target_location").filter(id=batch_id).first()
    if batch is None:
        raise ValidationError({"batch_id": "Dispatch batch not found."})
    if batch.status != DispatchBatch.BatchStatus.DRAFT:
        raise ValidationError({"status": f"Batch cannot be dispatched from '{batch.status}'."})

    now = timezone.now()
    batch.status = DispatchBatch.BatchStatus.DISPATCHED
    batch.dispatched_by = operator
    batch.dispatched_at = now
    batch.save(update_fields=["status", "dispatched_by", "dispatched_at", "updated_at"])

    active_order_ids = list(batch.items.filter(is_active=True).values_list("order_id", flat=True))
    Order.objects.filter(id__in=active_order_ids).update(
        status=Order.OrderStatus.DISPATCHED,
        updated_at=now,
    )

    record_audit_log(
        actor=operator,
        action="DISPATCH_BATCH_DISPATCHED",
        target_model="DispatchBatch",
        target_id=batch.id,
        location=batch.target_location,
        metadata={"batch_code": batch.batch_code, "order_count": len(active_order_ids)},
        request=request,
    )
    return batch


@transaction.atomic
def mark_batch_arrived(*, batch_id: int, operator, request=None) -> DispatchBatch:
    batch = DispatchBatch.objects.select_for_update().select_related("target_location").filter(id=batch_id).first()
    if batch is None:
        raise ValidationError({"batch_id": "Dispatch batch not found."})
    if not assert_operator_location_access(operator, batch.target_location_id):
        raise PermissionDenied("You are not authorized for this mini-canteen's dispatch batch.")
    if batch.status != DispatchBatch.BatchStatus.DISPATCHED:
        raise ValidationError({"status": f"Batch must be DISPATCHED before marking arrival (current: '{batch.status}')."})

    now = timezone.now()
    batch.status = DispatchBatch.BatchStatus.ARRIVED
    batch.arrived_at = now
    batch.save(update_fields=["status", "arrived_at", "updated_at"])

    active_order_ids = list(batch.items.filter(is_active=True).values_list("order_id", flat=True))
    Order.objects.filter(id__in=active_order_ids).update(
        status=Order.OrderStatus.ARRIVED_AT_MINI_CANTEEN,
        updated_at=now,
    )

    record_audit_log(
        actor=operator,
        action="DISPATCH_BATCH_ARRIVED",
        target_model="DispatchBatch",
        target_id=batch.id,
        location=batch.target_location,
        metadata={"batch_code": batch.batch_code},
        request=request,
    )
    return batch


@transaction.atomic
def receive_dispatch_batch(
    *,
    batch_id: int,
    operator,
    item_updates: list[dict] | None = None,
    request=None,
) -> DispatchBatch:
    """Mini-canteen operator confirms receipt of batch and moves orders to READY_FOR_COLLECTION."""
    batch = DispatchBatch.objects.select_for_update().select_related("target_location").filter(id=batch_id).first()
    if batch is None:
        raise ValidationError({"batch_id": "Dispatch batch not found."})
    if not operator.is_mini_canteen_operator or batch.target_location_id not in operator.get_active_canteen_location_ids():
        raise PermissionDenied("Only the assigned Mini-Canteen Operator can receive this batch.")
    if batch.status not in {DispatchBatch.BatchStatus.DISPATCHED, DispatchBatch.BatchStatus.ARRIVED}:
        raise ValidationError({"status": f"Batch cannot be received from status '{batch.status}'."})

    now = timezone.now()
    if batch.arrived_at is None:
        batch.arrived_at = now
    batch.status = DispatchBatch.BatchStatus.RECEIVED
    batch.received_by = operator
    batch.received_at = now
    batch.save(update_fields=["status", "arrived_at", "received_by", "received_at", "updated_at"])

    status_map = {
        entry["order_id"]: entry.get("received_status", DispatchBatchItem.ReceivedStatus.RECEIVED)
        for entry in (item_updates or [])
    }

    ready_order_ids = []
    for batch_item in batch.items.filter(is_active=True).select_related("order"):
        new_item_status = status_map.get(batch_item.order_id, DispatchBatchItem.ReceivedStatus.RECEIVED)
        batch_item.received_status = new_item_status
        batch_item.save(update_fields=["received_status"])
        if new_item_status == DispatchBatchItem.ReceivedStatus.RECEIVED:
            ready_order_ids.append(batch_item.order_id)

    if ready_order_ids:
        Order.objects.filter(id__in=ready_order_ids).update(
            status=Order.OrderStatus.READY_FOR_COLLECTION,
            updated_at=now,
        )

    record_audit_log(
        actor=operator,
        action="DISPATCH_BATCH_RECEIVED",
        target_model="DispatchBatch",
        target_id=batch.id,
        location=batch.target_location,
        metadata={"batch_code": batch.batch_code, "ready_order_count": len(ready_order_ids)},
        request=request,
    )
    return batch


@transaction.atomic
def verify_collection_pin(
    *,
    operator,
    pin: str,
    order_id: int | None = None,
    order_number: str | None = None,
    request=None,
) -> tuple[Collection, bool, str | None]:
    """
    Verify a customer's single-use Collection PIN atomically.
    Returns (collection, success, error_message).
    Does NOT raise on PIN mismatch so failed_attempts & audit log persist.
    """
    qs = Order.objects.select_for_update().select_related("location")
    if order_id is not None:
        order = qs.filter(id=order_id).first()
    elif order_number:
        order = qs.filter(order_number=order_number.strip()).first()
    else:
        raise ValidationError({"order": "order_id or order_number is required."})

    if order is None:
        raise ValidationError({"order": "Order not found."})

    if not assert_operator_location_access(operator, order.location_id):
        raise PermissionDenied("You are not authorized to verify collections for this location.")

    collection = Collection.objects.select_for_update().filter(order=order).first()
    if collection is None:
        raise ValidationError({"order": "No collection PIN has been issued for this order."})

    if collection.is_collected or order.status == Order.OrderStatus.COMPLETED:
        return collection, False, "Collection has already been confirmed; PIN cannot be reused."

    if order.status not in {
        Order.OrderStatus.READY_FOR_COLLECTION,
        Order.OrderStatus.ARRIVED_AT_MINI_CANTEEN,
    }:
        return collection, False, f"Order is not ready for collection (current status: {order.status})."

    if not verify_collection_pin_hash(pin, collection.pin_hash):
        collection.failed_attempts += 1
        collection.save(update_fields=["failed_attempts"])
        record_audit_log(
            actor=operator,
            action="COLLECTION_FAILED_PIN",
            target_model="Collection",
            target_id=collection.id,
            location=order.location,
            metadata={
                "order_number": order.order_number,
                "failed_attempts": collection.failed_attempts,
            },
            request=request,
        )
        return collection, False, "Invalid collection PIN."

    now = timezone.now()
    collection.is_collected = True
    collection.collected_at = now
    collection.verified_by = operator
    collection.pin_encrypted = ""  # Wipe encrypted PIN after single-use verification
    collection.save(
        update_fields=["is_collected", "collected_at", "verified_by", "pin_encrypted"]
    )

    order.status = Order.OrderStatus.COMPLETED
    order.completed_at = now
    order.save(update_fields=["status", "completed_at", "updated_at"])

    record_audit_log(
        actor=operator,
        action="COLLECTION_VERIFIED",
        target_model="Collection",
        target_id=collection.id,
        location=order.location,
        metadata={
            "order_number": order.order_number,
            "collected_at": now.isoformat(),
        },
        request=request,
    )
    return collection, True, None


@transaction.atomic
def request_partial_fulfilment(
    *,
    order_id: int,
    operator,
    items_adjustments: list[dict],
    reason: str = "",
    request=None,
) -> FulfilmentRequest:
    """
    Create an in-app partial fulfilment approval request with a 5-minute student response window.
    """
    order = Order.objects.select_for_update().select_related("location").filter(id=order_id).first()
    if order is None:
        raise ValidationError({"order_id": "Order not found."})

    if not assert_operator_location_access(operator, order.location_id):
        raise PermissionDenied("You are not authorized for this order's location.")

    if order.status not in {Order.OrderStatus.CONFIRMED, Order.OrderStatus.PREPARING}:
        raise ValidationError(
            {"order": f"Partial fulfilment cannot be requested when order is '{order.status}'."}
        )
    if FulfilmentRequest.objects.filter(
        order=order,
        status=FulfilmentRequest.FulfilmentStatus.PENDING_STUDENT_APPROVAL,
    ).exists():
        raise ValidationError({"order": "There is already a pending partial fulfilment request for this order."})

    order_items = {oi.id: oi for oi in order.items.all()}
    if not items_adjustments:
        raise ValidationError({"items": "Provide adjusted fulfilled quantities for order items."})

    proposed_map = {}
    for entry in items_adjustments:
        oi_id = entry["order_item_id"]
        qty = int(entry["fulfilled_quantity"])
        if oi_id not in order_items:
            raise ValidationError({"items": f"OrderItem {oi_id} does not belong to this order."})
        oi = order_items[oi_id]
        if qty < 0 or qty > oi.quantity:
            raise ValidationError(
                {"items": f"Fulfilled quantity for {oi.item_name_snapshot} must be between 0 and {oi.quantity}."}
            )
        proposed_map[oi_id] = qty

    proposed_items = []
    revised_amount = Decimal("0.00")
    has_reduction = False
    for oi in order_items.values():
        new_qty = proposed_map.get(oi.id, oi.quantity)
        if new_qty < oi.quantity:
            has_reduction = True
        line_total = (oi.unit_price_snapshot * new_qty).quantize(Decimal("0.01"))
        revised_amount += line_total
        proposed_items.append(
            {
                "order_item_id": oi.id,
                "food_item_id": oi.food_item_id,
                "item_name": oi.item_name_snapshot,
                "unit_price": str(oi.unit_price_snapshot),
                "ordered_quantity": oi.quantity,
                "proposed_quantity": new_qty,
                "revised_line_total": str(line_total),
            }
        )

    if not has_reduction:
        raise ValidationError({"items": "At least one item quantity must be reduced for partial fulfilment."})
    if revised_amount <= Decimal("0.00"):
        raise ValidationError(
            {"items": "Cannot create partial fulfilment with 0 remaining items; cancel order with full refund instead."}
        )

    original_amount = order.total_amount
    refund_amount = (original_amount - revised_amount).quantize(Decimal("0.01"))
    window_minutes = getattr(settings, "CANTEEN_PARTIAL_FULFILMENT_WINDOW_MINUTES", 5)
    now = timezone.now()

    fulfilment_req = FulfilmentRequest.objects.create(
        order=order,
        requested_by=operator,
        reason=reason,
        proposed_items=proposed_items,
        original_amount=original_amount,
        revised_amount=revised_amount,
        refund_amount=refund_amount,
        status=FulfilmentRequest.FulfilmentStatus.PENDING_STUDENT_APPROVAL,
        expires_at=now + timedelta(minutes=window_minutes),
    )

    order.status = Order.OrderStatus.AWAITING_PARTIAL_APPROVAL
    order.save(update_fields=["status", "updated_at"])

    record_audit_log(
        actor=operator,
        action="FULFILMENT_REQUESTED",
        target_model="FulfilmentRequest",
        target_id=fulfilment_req.id,
        location=order.location,
        metadata={
            "order_number": order.order_number,
            "original_amount": str(original_amount),
            "revised_amount": str(revised_amount),
            "refund_amount": str(refund_amount),
        },
        request=request,
    )
    return fulfilment_req


@transaction.atomic
def expire_fulfilment_request_if_needed(fulfilment_req: FulfilmentRequest, *, actor=None, request=None) -> bool:
    """
    If a pending partial fulfilment request is past its 5-minute window,
    cancel the order and issue a full refund. Returns True if expired/cancelled.
    """
    locked_req = (
        FulfilmentRequest.objects.select_for_update()
        .select_related("order", "order__location")
        .get(id=fulfilment_req.id)
    )
    if locked_req.status != FulfilmentRequest.FulfilmentStatus.PENDING_STUDENT_APPROVAL:
        return False

    now = timezone.now()
    if now <= locked_req.expires_at:
        return False

    order = Order.objects.select_for_update().get(id=locked_req.order_id)
    locked_req.status = FulfilmentRequest.FulfilmentStatus.TIMED_OUT_CANCELLED
    locked_req.responded_at = now
    locked_req.save(update_fields=["status", "responded_at"])

    order.status = Order.OrderStatus.CANCELLED
    order.cancelled_at = now
    order.cancellation_reason = "Partial fulfilment approval window (5 minutes) timed out."
    order.save(update_fields=["status", "cancelled_at", "cancellation_reason", "updated_at"])

    create_refund(
        order=order,
        amount=locked_req.original_amount,
        refund_type=Refund.RefundType.FULL,
        reason=Refund.RefundReason.PARTIAL_FULFILMENT_TIMEOUT,
        initiated_by=actor,
        fulfilment_request=locked_req,
        notes="Auto-cancelled and refunded due to 5-minute approval timeout.",
        request=request,
    )

    record_audit_log(
        actor=actor,
        action="FULFILMENT_TIMED_OUT",
        target_model="FulfilmentRequest",
        target_id=locked_req.id,
        location=order.location,
        metadata={"order_number": order.order_number},
        request=request,
    )
    return True


@transaction.atomic
def respond_to_partial_fulfilment(
    *,
    fulfilment_id: int,
    customer,
    decision: str,
    request=None,
) -> tuple[FulfilmentRequest, bool]:
    """
    Student approves or rejects a partial fulfilment request within 5 minutes.
    Returns (fulfilment_request, timed_out).
    """
    fulfilment_req = (
        FulfilmentRequest.objects.select_for_update()
        .select_related("order", "order__location")
        .filter(id=fulfilment_id)
        .first()
    )
    if fulfilment_req is None:
        raise ValidationError({"fulfilment_id": "Partial fulfilment request not found."})

    order = Order.objects.select_for_update().get(id=fulfilment_req.order_id)
    if order.customer_id != customer.id:
        raise PermissionDenied("You can only respond to partial fulfilment requests for your own orders.")

    if fulfilment_req.status != FulfilmentRequest.FulfilmentStatus.PENDING_STUDENT_APPROVAL:
        raise ValidationError({"status": f"Request is already resolved ({fulfilment_req.status})."})

    # Check 5-minute timeout first (commits cancellation & full refund cleanly)
    if expire_fulfilment_request_if_needed(fulfilment_req, actor=customer, request=request):
        fulfilment_req.refresh_from_db()
        return fulfilment_req, True

    normalized = decision.upper()
    if normalized not in ("APPROVE", "REJECT"):
        raise ValidationError({"decision": "Decision must be APPROVE or REJECT."})

    now = timezone.now()
    fulfilment_req.responded_at = now
    fulfilment_req.responded_by = customer

    if normalized == "REJECT":
        fulfilment_req.status = FulfilmentRequest.FulfilmentStatus.REJECTED
        fulfilment_req.save(update_fields=["status", "responded_at", "responded_by"])

        order.status = Order.OrderStatus.CANCELLED
        order.cancelled_at = now
        order.cancellation_reason = "Customer rejected partial fulfilment."
        order.save(update_fields=["status", "cancelled_at", "cancellation_reason", "updated_at"])

        create_refund(
            order=order,
            amount=fulfilment_req.original_amount,
            refund_type=Refund.RefundType.FULL,
            reason=Refund.RefundReason.PARTIAL_FULFILMENT_REJECTED,
            initiated_by=customer,
            fulfilment_request=fulfilment_req,
            notes="Customer rejected partial fulfilment; full refund processed.",
            request=request,
        )
        record_audit_log(
            actor=customer,
            action="FULFILMENT_REJECTED",
            target_model="FulfilmentRequest",
            target_id=fulfilment_req.id,
            location=order.location,
            metadata={"order_number": order.order_number},
            request=request,
        )
        return fulfilment_req, False

    # APPROVE
    fulfilment_req.status = FulfilmentRequest.FulfilmentStatus.APPROVED
    fulfilment_req.save(update_fields=["status", "responded_at", "responded_by"])

    proposed_by_item = {
        entry["order_item_id"]: int(entry["proposed_quantity"])
        for entry in fulfilment_req.proposed_items
    }
    for oi in OrderItem.objects.select_for_update().filter(order=order):
        if oi.id in proposed_by_item:
            qty = proposed_by_item[oi.id]
            oi.fulfilled_quantity = qty
            oi.is_fulfilled = qty > 0
            oi.line_total = (oi.unit_price_snapshot * qty).quantize(Decimal("0.01"))
            oi.save(update_fields=["fulfilled_quantity", "is_fulfilled", "line_total"])

    order.subtotal_amount = fulfilment_req.revised_amount
    order.total_amount = fulfilment_req.revised_amount
    order.status = Order.OrderStatus.PREPARING
    order.save(update_fields=["subtotal_amount", "total_amount", "status", "updated_at"])

    if fulfilment_req.refund_amount > Decimal("0.00"):
        create_refund(
            order=order,
            amount=fulfilment_req.refund_amount,
            refund_type=Refund.RefundType.PARTIAL,
            reason=Refund.RefundReason.PARTIAL_FULFILMENT_ADJUSTMENT,
            initiated_by=customer,
            fulfilment_request=fulfilment_req,
            notes="Customer approved partial fulfilment; partial refund issued.",
            request=request,
        )

    record_audit_log(
        actor=customer,
        action="FULFILMENT_APPROVED",
        target_model="FulfilmentRequest",
        target_id=fulfilment_req.id,
        location=order.location,
        metadata={
            "order_number": order.order_number,
            "revised_amount": str(fulfilment_req.revised_amount),
            "refund_amount": str(fulfilment_req.refund_amount),
        },
        request=request,
    )
    return fulfilment_req, False
