"""Database models for the CampusConnect Canteen & Payments module."""

from datetime import datetime, time
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower
from django.utils import timezone


IST = ZoneInfo("Asia/Kolkata")


class CanteenLocation(models.Model):
    """Approved CampusConnect canteen collection locations."""

    class LocationCode(models.TextChoices):
        MAIN = "MAIN", "Main Canteen"
        MCA = "MCA", "MCA Mini-Canteen"
        SNH = "SNH", "SNH Mini-Canteen"

    class LocationType(models.TextChoices):
        MAIN = "MAIN", "Main Canteen"
        MINI = "MINI", "Mini-Canteen"

    code = models.CharField(max_length=16, choices=LocationCode.choices, unique=True)
    name = models.CharField(max_length=100, unique=True)
    location_type = models.CharField(max_length=16, choices=LocationType.choices)
    order_cutoff_time = models.TimeField(
        null=True,
        blank=True,
        help_text="Daily order cutoff time in Asia/Kolkata (NULL means no cutoff).",
    )
    scheduled_arrival_time = models.TimeField(
        null=True,
        blank=True,
        help_text="Approved dispatch arrival time in Asia/Kolkata (12:30 PM for mini-canteens).",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "canteen_location"
        ordering = ["id"]
        indexes = [
            models.Index(fields=["location_type", "is_active"]),
        ]

    def is_past_cutoff(self, check_dt: datetime | None = None) -> bool:
        """
        Return True if check_dt (in Asia/Kolkata) is strictly past order_cutoff_time.
        Orders submitted at or before order_cutoff_time are eligible; after cutoff are rejected.
        """
        if self.order_cutoff_time is None:
            return False
        current = check_dt or timezone.now()
        if timezone.is_naive(current):
            current = timezone.make_aware(current, IST)
        local_dt = current.astimezone(IST)
        local_time = local_dt.timetz().replace(tzinfo=None)
        return local_time > self.order_cutoff_time

    def __str__(self) -> str:
        return f"{self.name} ({self.code})"


class FoodCategory(models.Model):
    """Food menu categories managed by Canteen Operators."""

    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "canteen_food_category"
        ordering = ["display_order", "name"]
        constraints = [
            models.UniqueConstraint(
                Lower("name"),
                name="uniq_canteen_food_category_name_ci",
            ),
        ]

    def __str__(self) -> str:
        return self.name


class FoodItem(models.Model):
    """Master food item catalog; availability is manually controlled."""

    category = models.ForeignKey(
        FoodCategory,
        on_delete=models.PROTECT,
        related_name="items",
    )
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    image = models.ImageField(upload_to="canteen/menu_items/", null=True, blank=True)
    is_enabled = models.BooleanField(default=True)
    is_available = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_food_items",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "canteen_food_item"
        ordering = ["category__display_order", "name"]
        constraints = [
            models.CheckConstraint(
                condition=Q(price__gt=Decimal("0.00")),
                name="canteen_food_item_price_positive",
            ),
            models.UniqueConstraint(
                Lower("name"),
                "category",
                name="uniq_canteen_food_item_name_per_category_ci",
            ),
        ]
        indexes = [
            models.Index(fields=["category", "is_enabled", "is_available"]),
        ]

    def __str__(self) -> str:
        return f"{self.name} (INR {self.price})"


class MenuAvailability(models.Model):
    """Location-specific manual availability configuration for food items."""

    food_item = models.ForeignKey(
        FoodItem,
        on_delete=models.CASCADE,
        related_name="location_availabilities",
    )
    location = models.ForeignKey(
        CanteenLocation,
        on_delete=models.CASCADE,
        related_name="menu_availabilities",
    )
    is_available = models.BooleanField(default=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="updated_menu_availabilities",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "canteen_menu_availability"
        constraints = [
            models.UniqueConstraint(
                fields=["food_item", "location"],
                name="uniq_canteen_menu_availability_item_location",
            ),
        ]
        indexes = [
            models.Index(fields=["location", "is_available"]),
        ]

    def __str__(self) -> str:
        status = "Available" if self.is_available else "Unavailable"
        return f"{self.food_item.name} @ {self.location.code}: {status}"


class Cart(models.Model):
    """Persistent shopping cart for authenticated CampusConnect customers."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="canteen_cart",
    )
    location = models.ForeignKey(
        CanteenLocation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="active_carts",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "canteen_cart"

    def __str__(self) -> str:
        return f"Cart({self.user.username})"


class CartItem(models.Model):
    """Line item inside a user's shopping cart."""

    cart = models.ForeignKey(
        Cart,
        on_delete=models.CASCADE,
        related_name="items",
    )
    food_item = models.ForeignKey(
        FoodItem,
        on_delete=models.CASCADE,
        related_name="cart_items",
    )
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "canteen_cart_item"
        constraints = [
            models.UniqueConstraint(
                fields=["cart", "food_item"],
                name="uniq_canteen_cart_item",
            ),
            models.CheckConstraint(
                condition=Q(quantity__gte=1),
                name="canteen_cart_item_quantity_gte_1",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.food_item.name} x {self.quantity}"


class Order(models.Model):
    """Canteen food order assigned to a specific collection location."""

    class OrderStatus(models.TextChoices):
        PENDING_PAYMENT = "PENDING_PAYMENT", "Pending Payment"
        CONFIRMED = "CONFIRMED", "Confirmed"
        PREPARING = "PREPARING", "Preparing"
        AWAITING_PARTIAL_APPROVAL = (
            "AWAITING_PARTIAL_APPROVAL",
            "Awaiting Partial Fulfilment Approval",
        )
        READY_FOR_COLLECTION = "READY_FOR_COLLECTION", "Ready for Collection"
        DISPATCHED = "DISPATCHED", "Dispatched"
        ARRIVED_AT_MINI_CANTEEN = "ARRIVED_AT_MINI_CANTEEN", "Arrived at Mini-Canteen"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"
        EXPIRED_UNPAID = "EXPIRED_UNPAID", "Expired (Unpaid)"

    order_number = models.CharField(max_length=32, unique=True)
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="canteen_orders",
    )
    location = models.ForeignKey(
        CanteenLocation,
        on_delete=models.PROTECT,
        related_name="orders",
    )
    status = models.CharField(
        max_length=32,
        choices=OrderStatus.choices,
        default=OrderStatus.PENDING_PAYMENT,
        db_index=True,
    )
    subtotal_amount = models.DecimalField(max_digits=10, decimal_places=2)
    delivery_fee = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    refunded_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    payment_deadline = models.DateTimeField()
    idempotency_key = models.CharField(max_length=128, null=True, blank=True)
    notes = models.TextField(blank=True)
    placed_at = models.DateTimeField(default=timezone.now, db_index=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancellation_reason = models.TextField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "canteen_order"
        ordering = ["-placed_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(delivery_fee=Decimal("0.00")),
                name="canteen_order_delivery_fee_free",
            ),
            models.CheckConstraint(
                condition=(
                    Q(subtotal_amount__gte=Decimal("0.00"))
                    & Q(total_amount__gte=Decimal("0.00"))
                    & Q(refunded_amount__gte=Decimal("0.00"))
                ),
                name="canteen_order_amounts_non_negative",
            ),
            models.UniqueConstraint(
                fields=["customer", "idempotency_key"],
                condition=Q(idempotency_key__isnull=False),
                name="uniq_canteen_order_customer_idempotency",
            ),
        ]
        indexes = [
            models.Index(fields=["customer", "placed_at"]),
            models.Index(fields=["location", "status"]),
            models.Index(fields=["status", "payment_deadline"]),
        ]

    def __str__(self) -> str:
        return f"{self.order_number} ({self.location.code} - {self.status})"


class OrderItem(models.Model):
    """Immutable historical line item snapshot for an order."""

    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="items",
    )
    food_item = models.ForeignKey(
        FoodItem,
        on_delete=models.PROTECT,
        related_name="order_items",
    )
    item_name_snapshot = models.CharField(max_length=150)
    unit_price_snapshot = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    fulfilled_quantity = models.PositiveIntegerField(default=0)
    line_total = models.DecimalField(max_digits=10, decimal_places=2)
    is_fulfilled = models.BooleanField(default=True)

    class Meta:
        db_table = "canteen_order_item"
        constraints = [
            models.UniqueConstraint(
                fields=["order", "food_item"],
                name="uniq_canteen_order_item_food",
            ),
            models.CheckConstraint(
                condition=Q(quantity__gte=1) & Q(unit_price_snapshot__gt=Decimal("0.00")),
                name="canteen_order_item_valid",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.item_name_snapshot} x {self.quantity} ({self.order.order_number})"


class Payment(models.Model):
    """Payment record supporting simulated/test-mode verification and idempotency."""

    class PaymentStatus(models.TextChoices):
        INITIATED = "INITIATED", "Initiated"
        PENDING = "PENDING", "Pending"
        SUCCESS = "SUCCESS", "Success"
        FAILED = "FAILED", "Failed"
        EXPIRED = "EXPIRED", "Expired"

    class GatewayMode(models.TextChoices):
        SIMULATED = "SIMULATED", "Simulated Demonstration"
        TEST_GATEWAY = "TEST_GATEWAY", "Gateway Test Mode"

    order = models.ForeignKey(
        Order,
        on_delete=models.PROTECT,
        related_name="payments",
    )
    initiated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="initiated_canteen_payments",
    )
    gateway_mode = models.CharField(
        max_length=24,
        choices=GatewayMode.choices,
        default=GatewayMode.SIMULATED,
    )
    is_simulated = models.BooleanField(default=True)
    payment_reference = models.CharField(max_length=64, unique=True)
    gateway_transaction_id = models.CharField(max_length=128, null=True, blank=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=8, default="INR")
    status = models.CharField(
        max_length=16,
        choices=PaymentStatus.choices,
        default=PaymentStatus.INITIATED,
        db_index=True,
    )
    idempotency_key = models.CharField(max_length=128, unique=True)
    verification_payload = models.JSONField(default=dict, blank=True)
    failure_reason = models.TextField(blank=True)
    expires_at = models.DateTimeField()
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "canteen_payment"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["order"],
                condition=Q(status="SUCCESS"),
                name="uniq_canteen_success_payment_per_order",
            ),
            models.UniqueConstraint(
                fields=["gateway_transaction_id"],
                condition=Q(gateway_transaction_id__isnull=False),
                name="uniq_canteen_gateway_txn_id_nonnull",
            ),
            models.CheckConstraint(
                condition=Q(amount__gt=Decimal("0.00")),
                name="canteen_payment_amount_positive",
            ),
        ]
        indexes = [
            models.Index(fields=["order", "status"]),
            models.Index(fields=["status", "expires_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.payment_reference} [{self.status}]"


class FulfilmentRequest(models.Model):
    """In-app partial fulfilment approval request with a 5-minute student response window."""

    class FulfilmentStatus(models.TextChoices):
        PENDING_STUDENT_APPROVAL = (
            "PENDING_STUDENT_APPROVAL",
            "Pending Student Approval",
        )
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        TIMED_OUT_CANCELLED = "TIMED_OUT_CANCELLED", "Timed Out & Cancelled"

    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="fulfilment_requests",
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="requested_fulfilments",
    )
    reason = models.TextField(blank=True)
    proposed_items = models.JSONField(default=list)
    original_amount = models.DecimalField(max_digits=10, decimal_places=2)
    revised_amount = models.DecimalField(max_digits=10, decimal_places=2)
    refund_amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(
        max_length=32,
        choices=FulfilmentStatus.choices,
        default=FulfilmentStatus.PENDING_STUDENT_APPROVAL,
        db_index=True,
    )
    expires_at = models.DateTimeField()
    responded_at = models.DateTimeField(null=True, blank=True)
    responded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="responded_fulfilments",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "canteen_fulfilment_request"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["order"],
                condition=Q(status="PENDING_STUDENT_APPROVAL"),
                name="uniq_canteen_pending_fulfilment_per_order",
            ),
            models.CheckConstraint(
                condition=(
                    Q(original_amount__gte=Decimal("0.00"))
                    & Q(revised_amount__gte=Decimal("0.00"))
                    & Q(refund_amount__gte=Decimal("0.00"))
                ),
                name="canteen_fulfilment_amounts_non_negative",
            ),
        ]

    def __str__(self) -> str:
        return f"FulfilmentRequest({self.order.order_number} - {self.status})"


class Refund(models.Model):
    """Full and partial refund records linked to verified payments."""

    class RefundType(models.TextChoices):
        FULL = "FULL", "Full Refund"
        PARTIAL = "PARTIAL", "Partial Refund"

    class RefundStatus(models.TextChoices):
        INITIATED = "INITIATED", "Initiated"
        PROCESSED = "PROCESSED", "Processed"
        FAILED = "FAILED", "Failed"

    class RefundReason(models.TextChoices):
        PARTIAL_FULFILMENT_ADJUSTMENT = (
            "PARTIAL_FULFILMENT_ADJUSTMENT",
            "Partial Fulfilment Adjustment",
        )
        PARTIAL_FULFILMENT_REJECTED = (
            "PARTIAL_FULFILMENT_REJECTED",
            "Partial Fulfilment Rejected",
        )
        PARTIAL_FULFILMENT_TIMEOUT = (
            "PARTIAL_FULFILMENT_TIMEOUT",
            "Partial Fulfilment Approval Timeout",
        )
        OPERATOR_CANCELLED_UNFULFILLABLE = (
            "OPERATOR_CANCELLED_UNFULFILLABLE",
            "Operator Cancelled (Unfulfillable)",
        )

    order = models.ForeignKey(
        Order,
        on_delete=models.PROTECT,
        related_name="refunds",
    )
    payment = models.ForeignKey(
        Payment,
        on_delete=models.PROTECT,
        related_name="refunds",
    )
    refund_reference = models.CharField(max_length=64, unique=True)
    refund_type = models.CharField(max_length=16, choices=RefundType.choices)
    reason = models.CharField(max_length=48, choices=RefundReason.choices)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(
        max_length=16,
        choices=RefundStatus.choices,
        default=RefundStatus.PROCESSED,
        db_index=True,
    )
    is_simulated = models.BooleanField(default=True)
    initiated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="initiated_canteen_refunds",
    )
    fulfilment_request = models.ForeignKey(
        FulfilmentRequest,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="refunds",
    )
    notes = models.TextField(blank=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "canteen_refund"
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=Decimal("0.00")),
                name="canteen_refund_amount_positive",
            ),
        ]
        indexes = [
            models.Index(fields=["order", "status"]),
        ]

    def __str__(self) -> str:
        return f"{self.refund_reference} ({self.refund_type} INR {self.amount})"


class DispatchBatch(models.Model):
    """Main-canteen dispatch batch for MCA or SNH mini-canteen (FREE delivery, 12:30 PM arrival)."""

    class BatchStatus(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        DISPATCHED = "DISPATCHED", "Dispatched"
        ARRIVED = "ARRIVED", "Arrived at Mini-Canteen"
        RECEIVED = "RECEIVED", "Received by Mini-Canteen"

    batch_code = models.CharField(max_length=32, unique=True)
    target_location = models.ForeignKey(
        CanteenLocation,
        on_delete=models.PROTECT,
        related_name="dispatch_batches",
    )
    scheduled_arrival_at = models.DateTimeField()
    status = models.CharField(
        max_length=16,
        choices=BatchStatus.choices,
        default=BatchStatus.DRAFT,
        db_index=True,
    )
    delivery_fee = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_dispatch_batches",
    )
    dispatched_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="dispatched_batches",
    )
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="received_dispatch_batches",
    )
    dispatched_at = models.DateTimeField(null=True, blank=True)
    arrived_at = models.DateTimeField(null=True, blank=True)
    received_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "canteen_dispatch_batch"
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(delivery_fee=Decimal("0.00")),
                name="canteen_dispatch_delivery_fee_free",
            ),
        ]
        indexes = [
            models.Index(fields=["target_location", "status"]),
        ]

    def clean(self):
        super().clean()
        if self.target_location.location_type != CanteenLocation.LocationType.MINI:
            raise ValidationError("Dispatch batches can only target mini-canteen locations.")

    def __str__(self) -> str:
        return f"{self.batch_code} -> {self.target_location.code} [{self.status}]"


class DispatchBatchItem(models.Model):
    """Order assigned to a dispatch batch; partial unique index blocks multiple active batches."""

    class ReceivedStatus(models.TextChoices):
        PENDING = "PENDING", "Pending"
        RECEIVED = "RECEIVED", "Received"
        ISSUE_REPORTED = "ISSUE_REPORTED", "Issue Reported"

    batch = models.ForeignKey(
        DispatchBatch,
        on_delete=models.CASCADE,
        related_name="items",
    )
    order = models.ForeignKey(
        Order,
        on_delete=models.PROTECT,
        related_name="dispatch_assignments",
    )
    is_active = models.BooleanField(default=True)
    received_status = models.CharField(
        max_length=24,
        choices=ReceivedStatus.choices,
        default=ReceivedStatus.PENDING,
    )
    added_at = models.DateTimeField(auto_now_add=True)
    notes = models.TextField(blank=True)

    class Meta:
        db_table = "canteen_dispatch_batch_item"
        constraints = [
            models.UniqueConstraint(
                fields=["order"],
                condition=Q(is_active=True),
                name="uniq_canteen_active_dispatch_per_order",
            ),
            models.UniqueConstraint(
                fields=["batch", "order"],
                name="uniq_canteen_dispatch_batch_order",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.batch.batch_code}: {self.order.order_number}"


class Collection(models.Model):
    """Secure single-use collection PIN record for an order."""

    order = models.OneToOneField(
        Order,
        on_delete=models.CASCADE,
        related_name="collection",
    )
    location = models.ForeignKey(
        CanteenLocation,
        on_delete=models.PROTECT,
        related_name="collections",
    )
    pin_hash = models.CharField(max_length=255)
    pin_encrypted = models.TextField(blank=True)
    failed_attempts = models.PositiveIntegerField(default=0)
    is_collected = models.BooleanField(default=False, db_index=True)
    collected_at = models.DateTimeField(null=True, blank=True)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="verified_canteen_collections",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "canteen_collection"
        indexes = [
            models.Index(fields=["location", "is_collected"]),
        ]

    def __str__(self) -> str:
        state = "Collected" if self.is_collected else "Pending"
        return f"Collection({self.order.order_number} - {state})"


class CanteenAuditLog(models.Model):
    """Immutable audit trail for sensitive canteen, payment, dispatch, and PIN operations."""

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="canteen_audit_logs",
    )
    actor_role = models.CharField(max_length=32, blank=True)
    action = models.CharField(max_length=64, db_index=True)
    target_model = models.CharField(max_length=64)
    target_id = models.CharField(max_length=64)
    location = models.ForeignKey(
        CanteenLocation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    metadata = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "canteen_audit_log"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["target_model", "target_id"]),
        ]

    def __str__(self) -> str:
        return f"[{self.created_at:%Y-%m-%d %H:%M}] {self.action} on {self.target_model}:{self.target_id}"


class CanteenNotification(models.Model):
    """Real-time inbox notification for Canteen and Mini-Canteen operators on confirmed orders."""

    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    location = models.ForeignKey(
        CanteenLocation,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    title = models.CharField(max_length=160)
    message = models.TextField()
    is_read = models.BooleanField(default=False, db_index=True)
    read_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="read_canteen_notifications",
    )
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "canteen_notification"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["location", "is_read", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.title} ({self.location.code})"
