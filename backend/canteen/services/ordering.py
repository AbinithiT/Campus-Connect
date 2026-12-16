"""Service layer for shopping cart and student food ordering."""

from datetime import timedelta
from decimal import Decimal
import uuid

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from canteen.audit import record_audit_log
from canteen.models import (
    CanteenLocation,
    Cart,
    CartItem,
    FoodItem,
    MenuAvailability,
    Order,
    OrderItem,
)


def generate_order_number() -> str:
    now_str = timezone.localtime(timezone.now()).strftime("%Y%m%d")
    suffix = uuid.uuid4().hex[:6].upper()
    return f"CC-ORD-{now_str}-{suffix}"


def is_food_item_available_at_location(food_item: FoodItem, location: CanteenLocation) -> bool:
    """Verify global item status, category status, and location-specific availability."""
    if not location.is_active:
        return False
    if not food_item.is_enabled or not food_item.is_available:
        return False
    if not food_item.category.is_active:
        return False
    availability = MenuAvailability.objects.filter(
        food_item=food_item,
        location=location,
    ).first()
    if availability is None:
        return False
    return availability.is_available


def get_or_create_user_cart(user) -> Cart:
    cart, _ = Cart.objects.get_or_create(user=user)
    return cart


@transaction.atomic
def set_cart_location(*, user, location: CanteenLocation) -> tuple[Cart, list[str]]:
    """Switch cart location and prune any existing items unavailable at that location."""
    if not location.is_active:
        raise ValidationError({"location": "Selected canteen location is not active."})

    cart = Cart.objects.select_for_update().filter(user=user).first()
    if cart is None:
        cart = Cart.objects.create(user=user, location=location)
        return cart, []

    removed_names: list[str] = []
    if cart.location_id != location.id:
        for ci in list(cart.items.select_related("food_item", "food_item__category")):
            if not is_food_item_available_at_location(ci.food_item, location):
                removed_names.append(ci.food_item.name)
                ci.delete()
        cart.location = location
        cart.save(update_fields=["location", "updated_at"])
    return cart, removed_names


@transaction.atomic
def add_item_to_cart(*, user, food_item: FoodItem, quantity: int, location: CanteenLocation | None = None) -> Cart:
    if quantity < 1:
        raise ValidationError({"quantity": "Quantity must be at least 1."})

    cart, _ = Cart.objects.select_for_update().get_or_create(user=user)
    target_location = location or cart.location
    if location is not None and cart.location_id != location.id:
        for ci in list(cart.items.select_related("food_item", "food_item__category")):
            if not is_food_item_available_at_location(ci.food_item, location):
                ci.delete()
        cart.location = location
        cart.save(update_fields=["location", "updated_at"])

    if target_location is not None:
        if target_location.is_past_cutoff():
            cutoff_display = target_location.order_cutoff_time.strftime("%I:%M %p").lstrip("0")
            raise ValidationError(
                {
                    "location": (
                        f"Orders for {target_location.name} must be placed at or before "
                        f"{cutoff_display} IST."
                    )
                }
            )
        if not is_food_item_available_at_location(food_item, target_location):
            raise ValidationError(
                {"food_item": f"{food_item.name} is not available at {target_location.name}."}
            )
    elif not food_item.is_enabled or not food_item.is_available or not food_item.category.is_active:
        raise ValidationError({"food_item": f"{food_item.name} is currently unavailable."})

    cart_item, created = CartItem.objects.select_for_update().get_or_create(
        cart=cart,
        food_item=food_item,
        defaults={"quantity": quantity},
    )
    if not created:
        cart_item.quantity += quantity
        cart_item.save(update_fields=["quantity"])
    return cart


@transaction.atomic
def create_order(
    *,
    customer,
    location: CanteenLocation,
    items_payload: list[dict] | None = None,
    use_cart: bool = True,
    notes: str = "",
    idempotency_key: str | None = None,
    request=None,
) -> tuple[Order, bool]:
    """
    Create an order inside an atomic transaction with server-side Asia/Kolkata cutoff
    enforcement, location-specific menu validation, and immutable price snapshots.
    Returns (order, created).
    """
    if idempotency_key:
        existing = (
            Order.objects.select_related("location")
            .prefetch_related("items")
            .filter(customer=customer, idempotency_key=idempotency_key)
            .first()
        )
        if existing is not None:
            return existing, False

    if not location.is_active:
        raise ValidationError({"location": "Selected canteen location is not active."})

    now = timezone.now()
    if location.is_past_cutoff(now):
        cutoff_display = location.order_cutoff_time.strftime("%I:%M %p").lstrip("0")
        raise ValidationError(
            {
                "location": (
                    f"Orders for {location.name} must be placed at or before "
                    f"{cutoff_display} IST."
                )
            }
        )

    cart = None
    resolved_items: list[tuple[FoodItem, int]] = []
    if items_payload:
        item_ids = [entry["food_item_id"] for entry in items_payload]
        food_map = {
            item.id: item
            for item in FoodItem.objects.select_related("category").filter(id__in=item_ids)
        }
        aggregated: dict[int, int] = {}
        for entry in items_payload:
            fid = entry["food_item_id"]
            qty = int(entry["quantity"])
            if qty < 1:
                raise ValidationError({"items": "Item quantity must be at least 1."})
            if fid not in food_map:
                raise ValidationError({"items": f"Food item {fid} does not exist."})
            aggregated[fid] = aggregated.get(fid, 0) + qty
        resolved_items = [(food_map[fid], qty) for fid, qty in aggregated.items()]
    elif use_cart:
        cart = Cart.objects.select_for_update().filter(user=customer).first()
        if not cart or not cart.items.exists():
            raise ValidationError({"cart": "Your shopping cart is empty."})
        cart_items = list(cart.items.select_related("food_item", "food_item__category"))
        resolved_items = [(ci.food_item, ci.quantity) for ci in cart_items]
    else:
        raise ValidationError({"items": "No order items provided."})

    if not resolved_items:
        raise ValidationError({"items": "At least one item is required to place an order."})

    subtotal = Decimal("0.00")
    order_items_to_create = []
    for food_item, quantity in resolved_items:
        if not is_food_item_available_at_location(food_item, location):
            raise ValidationError(
                {
                    "items": (
                        f"'{food_item.name}' is not currently available for ordering at "
                        f"{location.name}."
                    )
                }
            )
        line_total = (food_item.price * quantity).quantize(Decimal("0.01"))
        subtotal += line_total
        order_items_to_create.append(
            {
                "food_item": food_item,
                "item_name_snapshot": food_item.name,
                "unit_price_snapshot": food_item.price,
                "quantity": quantity,
                "fulfilled_quantity": 0,
                "line_total": line_total,
            }
        )

    grace_minutes = getattr(settings, "CANTEEN_PAYMENT_GRACE_MINUTES", 5)
    payment_deadline = now + timedelta(minutes=grace_minutes)

    try:
        order = Order.objects.create(
            order_number=generate_order_number(),
            customer=customer,
            location=location,
            status=Order.OrderStatus.PENDING_PAYMENT,
            subtotal_amount=subtotal,
            delivery_fee=Decimal("0.00"),
            total_amount=subtotal,
            payment_deadline=payment_deadline,
            idempotency_key=idempotency_key or None,
            notes=notes,
            placed_at=now,
        )
    except IntegrityError:
        if idempotency_key:
            existing = Order.objects.filter(customer=customer, idempotency_key=idempotency_key).first()
            if existing is not None:
                return existing, False
        raise

    OrderItem.objects.bulk_create(
        [OrderItem(order=order, **item_data) for item_data in order_items_to_create]
    )

    if cart is not None and not items_payload:
        cart.items.all().delete()
        cart.location = location
        cart.save(update_fields=["location", "updated_at"])

    record_audit_log(
        actor=customer,
        action="ORDER_CREATED",
        target_model="Order",
        target_id=order.id,
        location=location,
        metadata={
            "order_number": order.order_number,
            "total_amount": str(order.total_amount),
            "item_count": len(order_items_to_create),
        },
        request=request,
    )
    return order, True
