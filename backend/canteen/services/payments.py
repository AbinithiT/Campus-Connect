"""Service layer for payment initiation, idempotent verification, and refunds."""

from decimal import Decimal
import uuid

from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from canteen.audit import record_audit_log
from canteen.models import CanteenNotification, Collection, Order, Payment, Refund
from canteen.security import (
    encrypt_collection_pin,
    generate_collection_pin,
    hash_collection_pin,
)


def _generate_ref(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12].upper()}"


def create_collection_pin_for_order(order: Order) -> Collection:
    """Ensure a single secure Collection PIN record exists for a confirmed order."""
    existing = Collection.objects.filter(order=order).first()
    if existing is not None:
        return existing
    pin = generate_collection_pin()
    return Collection.objects.create(
        order=order,
        location=order.location,
        pin_hash=hash_collection_pin(pin),
        pin_encrypted=encrypt_collection_pin(pin),
    )


@transaction.atomic
def initiate_payment(
    *,
    order_id: int,
    customer,
    gateway_mode: str = Payment.GatewayMode.SIMULATED,
    idempotency_key: str | None = None,
    request=None,
) -> tuple[Payment, bool]:
    """
    Initiate a simulated/test-mode payment within the approved 5-minute grace period.
    """
    order = Order.objects.select_for_update().select_related("location").filter(id=order_id).first()
    if order is None:
        raise ValidationError({"order_id": "Order not found."})
    if order.customer_id != customer.id:
        raise ValidationError({"order_id": "You can only pay for your own orders."})

    if idempotency_key:
        existing_by_key = Payment.objects.filter(idempotency_key=idempotency_key).first()
        if existing_by_key is not None:
            if existing_by_key.order_id != order.id:
                raise ValidationError({"idempotency_key": "Idempotency key belongs to a different order."})
            return existing_by_key, False

    if order.status != Order.OrderStatus.PENDING_PAYMENT:
        raise ValidationError({"order": f"Order cannot be paid in status '{order.status}'."})

    now = timezone.now()
    if now > order.payment_deadline:
        order.status = Order.OrderStatus.EXPIRED_UNPAID
        order.cancelled_at = now
        order.cancellation_reason = "Payment grace period (5 minutes) expired."
        order.save(update_fields=["status", "cancelled_at", "cancellation_reason", "updated_at"])
        Payment.objects.filter(
            order=order,
            status__in=[Payment.PaymentStatus.INITIATED, Payment.PaymentStatus.PENDING],
        ).update(status=Payment.PaymentStatus.EXPIRED, updated_at=now)
        raise ValidationError({"payment": "Payment grace period (5 minutes) has expired."})

    # Reuse an active pending payment for this order if no distinct key was given
    if not idempotency_key:
        active_pending = Payment.objects.filter(
            order=order,
            status__in=[Payment.PaymentStatus.INITIATED, Payment.PaymentStatus.PENDING],
            expires_at__gte=now,
        ).first()
        if active_pending is not None:
            return active_pending, False

    resolved_key = idempotency_key or f"PAY-{order.order_number}-{uuid.uuid4().hex[:10]}"
    payment = Payment.objects.create(
        order=order,
        initiated_by=customer,
        gateway_mode=gateway_mode,
        is_simulated=True,
        payment_reference=_generate_ref("CCPAY"),
        amount=order.total_amount,
        currency="INR",
        status=Payment.PaymentStatus.PENDING,
        idempotency_key=resolved_key,
        expires_at=order.payment_deadline,
    )
    record_audit_log(
        actor=customer,
        action="PAYMENT_INITIATED",
        target_model="Payment",
        target_id=payment.id,
        location=order.location,
        metadata={
            "order_number": order.order_number,
            "payment_reference": payment.payment_reference,
            "amount": str(payment.amount),
            "is_simulated": payment.is_simulated,
        },
        request=request,
    )
    return payment, True


@transaction.atomic
def verify_payment(
    *,
    payment_reference: str,
    customer=None,
    outcome: str = "SUCCESS",
    gateway_transaction_id: str | None = None,
    failure_reason: str = "",
    payload: dict | None = None,
    request=None,
) -> tuple[Payment, bool, bool]:
    """
    Backend payment verification designed to be strictly idempotent.
    Returns (payment, already_verified, expired).
    """
    payment = (
        Payment.objects.select_for_update()
        .select_related("order", "order__location")
        .filter(payment_reference=payment_reference)
        .first()
    )
    if payment is None:
        raise ValidationError({"payment_reference": "Payment record not found."})

    order = Order.objects.select_for_update().get(id=payment.order_id)
    if customer is not None and order.customer_id != customer.id:
        raise ValidationError({"payment_reference": "You are not authorized to verify this payment."})

    # Idempotency: already succeeded
    if payment.status == Payment.PaymentStatus.SUCCESS:
        return payment, True, False

    now = timezone.now()
    if payment.status == Payment.PaymentStatus.EXPIRED or now > payment.expires_at or now > order.payment_deadline:
        payment.status = Payment.PaymentStatus.EXPIRED
        payment.save(update_fields=["status", "updated_at"])
        if order.status == Order.OrderStatus.PENDING_PAYMENT:
            order.status = Order.OrderStatus.EXPIRED_UNPAID
            order.cancelled_at = now
            order.cancellation_reason = "Payment grace period (5 minutes) expired."
            order.save(update_fields=["status", "cancelled_at", "cancellation_reason", "updated_at"])
        return payment, False, True

    if payment.status == Payment.PaymentStatus.FAILED:
        raise ValidationError({"payment": "This payment attempt has already failed. Please initiate a new payment."})

    # Check if another payment already succeeded for this order
    already_paid = Payment.objects.filter(
        order=order,
        status=Payment.PaymentStatus.SUCCESS,
    ).exclude(id=payment.id).exists()
    if already_paid:
        raise ValidationError({"order": "This order has already been paid."})

    normalized_outcome = outcome.upper()
    if normalized_outcome not in ("SUCCESS", "FAILED"):
        raise ValidationError({"outcome": "Outcome must be SUCCESS or FAILED."})

    if normalized_outcome == "FAILED":
        payment.status = Payment.PaymentStatus.FAILED
        payment.failure_reason = failure_reason or "Simulated payment failure."
        payment.verification_payload = payload or {}
        payment.save(update_fields=["status", "failure_reason", "verification_payload", "updated_at"])
        record_audit_log(
            actor=customer or order.customer,
            action="PAYMENT_FAILED",
            target_model="Payment",
            target_id=payment.id,
            location=order.location,
            metadata={
                "order_number": order.order_number,
                "payment_reference": payment.payment_reference,
                "reason": payment.failure_reason,
            },
            request=request,
        )
        return payment, False, False

    # Mark SUCCESS atomically
    payment.status = Payment.PaymentStatus.SUCCESS
    payment.gateway_transaction_id = gateway_transaction_id or _generate_ref("SIMTXN")
    payment.verification_payload = payload or {"verified_mode": payment.gateway_mode}
    payment.verified_at = now
    try:
        payment.save(
            update_fields=[
                "status",
                "gateway_transaction_id",
                "verification_payload",
                "verified_at",
                "updated_at",
            ]
        )
    except IntegrityError as exc:
        raise ValidationError({"payment": "Duplicate successful payment or gateway transaction detected."}) from exc

    order.status = Order.OrderStatus.CONFIRMED
    order.confirmed_at = now
    order.save(update_fields=["status", "confirmed_at", "updated_at"])

    # Initialize fulfilled quantities to ordered quantities
    confirmed_items = list(order.items.all())
    for item in confirmed_items:
        item.fulfilled_quantity = item.quantity
        item.is_fulfilled = True
        item.save(update_fields=["fulfilled_quantity", "is_fulfilled"])

    # Create single-use collection PIN
    create_collection_pin_for_order(order)

    # Notify Canteen Admin (and Mini-Canteen Operator if applicable) of confirmed order
    items_summary = ", ".join(f"{it.item_name_snapshot} x {it.quantity}" for it in confirmed_items)
    CanteenNotification.objects.create(
        order=order,
        location=order.location,
        title=f"New Order Confirmed: {order.order_number}",
        message=(
            f"Order {order.order_number} placed by {order.customer.full_name or order.customer.email} "
            f"({order.customer.email}) for {order.location.name} — ₹{order.total_amount}. "
            f"Items: {items_summary}."
        ),
    )

    record_audit_log(
        actor=customer or order.customer,
        action="PAYMENT_VERIFIED",
        target_model="Payment",
        target_id=payment.id,
        location=order.location,
        metadata={
            "order_number": order.order_number,
            "payment_reference": payment.payment_reference,
            "gateway_transaction_id": payment.gateway_transaction_id,
            "amount": str(payment.amount),
            "is_simulated": payment.is_simulated,
        },
        request=request,
    )
    return payment, False, False


@transaction.atomic
def create_refund(
    *,
    order: Order,
    amount: Decimal,
    refund_type: str,
    reason: str,
    initiated_by=None,
    fulfilment_request=None,
    notes: str = "",
    allow_uncollected_override: bool = False,
    request=None,
) -> Refund:
    """
    Create a validated refund record against a verified SUCCESS payment.
    Enforces: uncollected ready/arrived orders cannot be refunded.
    """
    locked_order = Order.objects.select_for_update().get(id=order.id)
    non_refundable_uncollected_statuses = {
        Order.OrderStatus.READY_FOR_COLLECTION,
        Order.OrderStatus.ARRIVED_AT_MINI_CANTEEN,
    }
    if not allow_uncollected_override and locked_order.status in non_refundable_uncollected_statuses:
        raise ValidationError(
            {"order": "Uncollected orders are not refundable under CampusConnect policy."}
        )
    if locked_order.status in {
        Order.OrderStatus.COMPLETED,
        Order.OrderStatus.PENDING_PAYMENT,
        Order.OrderStatus.EXPIRED_UNPAID,
    }:
        raise ValidationError(
            {"order": f"Orders in status '{locked_order.status}' cannot be refunded."}
        )

    payment = (
        Payment.objects.select_for_update()
        .filter(order=locked_order, status=Payment.PaymentStatus.SUCCESS)
        .first()
    )
    if payment is None:
        raise ValidationError({"order": "No verified successful payment found for this order."})

    already_refunded = (
        Refund.objects.filter(payment=payment, status=Refund.RefundStatus.PROCESSED)
        .aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )
    remaining_refundable = (payment.amount - already_refunded).quantize(Decimal("0.01"))
    requested_amount = Decimal(amount).quantize(Decimal("0.01"))

    if requested_amount <= Decimal("0.00"):
        raise ValidationError({"amount": "Refund amount must be greater than 0."})
    if requested_amount > remaining_refundable:
        raise ValidationError(
            {
                "amount": (
                    f"Refund amount ({requested_amount}) exceeds remaining refundable "
                    f"balance ({remaining_refundable})."
                )
            }
        )

    now = timezone.now()
    refund = Refund.objects.create(
        order=locked_order,
        payment=payment,
        refund_reference=_generate_ref("CCREF"),
        refund_type=refund_type,
        reason=reason,
        amount=requested_amount,
        status=Refund.RefundStatus.PROCESSED,
        is_simulated=payment.is_simulated,
        initiated_by=initiated_by,
        fulfilment_request=fulfilment_request,
        notes=notes,
        processed_at=now,
    )

    locked_order.refunded_amount = (already_refunded + requested_amount).quantize(Decimal("0.01"))
    locked_order.save(update_fields=["refunded_amount", "updated_at"])

    record_audit_log(
        actor=initiated_by,
        action="REFUND_PROCESSED",
        target_model="Refund",
        target_id=refund.id,
        location=locked_order.location,
        metadata={
            "order_number": locked_order.order_number,
            "refund_reference": refund.refund_reference,
            "refund_type": refund_type,
            "reason": reason,
            "amount": str(requested_amount),
        },
        request=request,
    )
    return refund
