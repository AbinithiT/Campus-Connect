"""DRF serializers for the CampusConnect Canteen & Payments module."""

from decimal import Decimal
import os

from rest_framework import serializers

from canteen.models import (
    CanteenAuditLog,
    CanteenLocation,
    CanteenNotification,
    Cart,
    CartItem,
    Collection,
    DispatchBatch,
    DispatchBatchItem,
    FoodCategory,
    FoodItem,
    FulfilmentRequest,
    MenuAvailability,
    Order,
    OrderItem,
    Payment,
    Refund,
)
from canteen.security import decrypt_collection_pin


class CanteenLocationSerializer(serializers.ModelSerializer):
    is_past_cutoff = serializers.SerializerMethodField()

    class Meta:
        model = CanteenLocation
        fields = [
            "id",
            "code",
            "name",
            "location_type",
            "order_cutoff_time",
            "scheduled_arrival_time",
            "is_active",
            "is_past_cutoff",
        ]
        read_only_fields = fields

    def get_is_past_cutoff(self, obj: CanteenLocation) -> bool:
        return obj.is_past_cutoff()


class FoodCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = FoodCategory
        fields = [
            "id",
            "name",
            "description",
            "display_order",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_name(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Category name cannot be blank.")
        qs = FoodCategory.objects.filter(name__iexact=cleaned)
        if self.instance is not None:
            qs = qs.exclude(id=self.instance.id)
        if qs.exists():
            raise serializers.ValidationError("A food category with this name already exists.")
        return cleaned


class MenuAvailabilitySerializer(serializers.ModelSerializer):
    location_code = serializers.CharField(source="location.code", read_only=True)
    location_name = serializers.CharField(source="location.name", read_only=True)

    class Meta:
        model = MenuAvailability
        fields = [
            "id",
            "location",
            "location_code",
            "location_name",
            "is_available",
            "updated_at",
        ]
        read_only_fields = ["id", "location_code", "location_name", "updated_at"]


class FoodItemSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    location_availabilities = MenuAvailabilitySerializer(many=True, read_only=True)
    available_location_codes = serializers.ListField(
        child=serializers.CharField(),
        write_only=True,
        required=False,
    )

    class Meta:
        model = FoodItem
        fields = [
            "id",
            "category",
            "category_name",
            "name",
            "description",
            "price",
            "image",
            "is_enabled",
            "is_available",
            "location_availabilities",
            "available_location_codes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "category_name", "location_availabilities", "created_at", "updated_at"]

    def validate_price(self, value: Decimal) -> Decimal:
        if value <= Decimal("0.00"):
            raise serializers.ValidationError("Food item price must be greater than 0.00.")
        return value

    def validate_image(self, image):
        if image is None:
            return image
        ext = os.path.splitext(image.name)[1].lower()
        if ext not in {".jpg", ".jpeg", ".png", ".webp"}:
            raise serializers.ValidationError("Only JPG, PNG, and WEBP images are allowed.")
        if image.size > 5 * 1024 * 1024:
            raise serializers.ValidationError("Image size must not exceed 5 MB.")
        return image

    def validate(self, attrs):
        category = attrs.get("category") or getattr(self.instance, "category", None)
        name = attrs.get("name") or getattr(self.instance, "name", None)
        if name:
            cleaned_name = name.strip()
            attrs["name"] = cleaned_name
            if category is not None:
                qs = FoodItem.objects.filter(category=category, name__iexact=cleaned_name)
                if self.instance is not None:
                    qs = qs.exclude(id=self.instance.id)
                if qs.exists():
                    raise serializers.ValidationError(
                        {"name": "An item with this name already exists in this category."}
                    )
        return attrs


class LocationAvailabilityUpdateSerializer(serializers.Serializer):
    location_id = serializers.IntegerField(required=False)
    location_code = serializers.CharField(required=False)
    is_available = serializers.BooleanField(required=True)

    def validate(self, attrs):
        loc_id = attrs.get("location_id")
        loc_code = attrs.get("location_code")
        if loc_id is not None:
            location = CanteenLocation.objects.filter(id=loc_id, is_active=True).first()
        elif loc_code:
            location = CanteenLocation.objects.filter(code__iexact=loc_code.strip(), is_active=True).first()
        else:
            raise serializers.ValidationError("Either location_id or location_code is required.")
        if location is None:
            raise serializers.ValidationError("Target canteen location not found.")
        attrs["location"] = location
        return attrs


class CartItemSerializer(serializers.ModelSerializer):
    food_item_name = serializers.CharField(source="food_item.name", read_only=True)
    unit_price = serializers.DecimalField(
        source="food_item.price", max_digits=10, decimal_places=2, read_only=True
    )
    image = serializers.ImageField(source="food_item.image", read_only=True)
    line_total = serializers.SerializerMethodField()

    class Meta:
        model = CartItem
        fields = [
            "id",
            "food_item",
            "food_item_name",
            "unit_price",
            "image",
            "quantity",
            "line_total",
            "added_at",
        ]

    def get_line_total(self, obj: CartItem) -> str:
        return f"{(obj.food_item.price * obj.quantity):.2f}"


class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    location_detail = CanteenLocationSerializer(source="location", read_only=True)
    subtotal_amount = serializers.SerializerMethodField()
    delivery_fee = serializers.SerializerMethodField()
    total_amount = serializers.SerializerMethodField()

    class Meta:
        model = Cart
        fields = [
            "id",
            "location",
            "location_detail",
            "items",
            "subtotal_amount",
            "delivery_fee",
            "total_amount",
            "updated_at",
        ]

    def get_subtotal_amount(self, obj: Cart) -> str:
        total = sum((ci.food_item.price * ci.quantity for ci in obj.items.select_related("food_item")), Decimal("0.00"))
        return f"{total:.2f}"

    def get_delivery_fee(self, obj: Cart) -> str:
        return "0.00"

    def get_total_amount(self, obj: Cart) -> str:
        return self.get_subtotal_amount(obj)


class OrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = [
            "id",
            "food_item",
            "item_name_snapshot",
            "unit_price_snapshot",
            "quantity",
            "fulfilled_quantity",
            "line_total",
            "is_fulfilled",
        ]


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = [
            "id",
            "order",
            "gateway_mode",
            "is_simulated",
            "payment_reference",
            "gateway_transaction_id",
            "amount",
            "currency",
            "status",
            "failure_reason",
            "expires_at",
            "verified_at",
            "created_at",
        ]
        read_only_fields = fields


class RefundSerializer(serializers.ModelSerializer):
    order_number = serializers.CharField(source="order.order_number", read_only=True)
    initiated_by_username = serializers.CharField(
        source="initiated_by.username", read_only=True, default=None
    )

    class Meta:
        model = Refund
        fields = [
            "id",
            "order",
            "order_number",
            "payment",
            "refund_reference",
            "refund_type",
            "reason",
            "amount",
            "status",
            "is_simulated",
            "initiated_by_username",
            "fulfilment_request",
            "notes",
            "processed_at",
            "created_at",
        ]
        read_only_fields = fields


class FulfilmentRequestSerializer(serializers.ModelSerializer):
    order_number = serializers.CharField(source="order.order_number", read_only=True)
    requested_by_username = serializers.CharField(source="requested_by.username", read_only=True)

    class Meta:
        model = FulfilmentRequest
        fields = [
            "id",
            "order",
            "order_number",
            "requested_by_username",
            "reason",
            "proposed_items",
            "original_amount",
            "revised_amount",
            "refund_amount",
            "status",
            "expires_at",
            "responded_at",
            "created_at",
        ]
        read_only_fields = fields


class CollectionStatusSerializer(serializers.ModelSerializer):
    verified_by_username = serializers.CharField(
        source="verified_by.username", read_only=True, default=None
    )
    pin = serializers.SerializerMethodField()

    class Meta:
        model = Collection
        fields = [
            "id",
            "location",
            "is_collected",
            "collected_at",
            "verified_by_username",
            "pin",
        ]

    def get_pin(self, obj: Collection) -> str | None:
        request = self.context.get("request")
        if request is None or not request.user.is_authenticated:
            return None
        # Only the order owner (student/staff) sees their active uncollected PIN
        if obj.order.customer_id == request.user.id and not obj.is_collected:
            return decrypt_collection_pin(obj.pin_encrypted)
        return None


class OrderSerializer(serializers.ModelSerializer):
    customer_username = serializers.CharField(source="customer.username", read_only=True)
    customer_name = serializers.CharField(source="customer.full_name", read_only=True)
    location_code = serializers.CharField(source="location.code", read_only=True)
    location_name = serializers.CharField(source="location.name", read_only=True)
    items = OrderItemSerializer(many=True, read_only=True)
    payments = PaymentSerializer(many=True, read_only=True)
    refunds = RefundSerializer(many=True, read_only=True)
    fulfilment_requests = FulfilmentRequestSerializer(many=True, read_only=True)
    collection = CollectionStatusSerializer(read_only=True)

    class Meta:
        model = Order
        fields = [
            "id",
            "order_number",
            "customer",
            "customer_username",
            "customer_name",
            "location",
            "location_code",
            "location_name",
            "status",
            "subtotal_amount",
            "delivery_fee",
            "total_amount",
            "refunded_amount",
            "payment_deadline",
            "notes",
            "placed_at",
            "confirmed_at",
            "completed_at",
            "cancelled_at",
            "cancellation_reason",
            "items",
            "payments",
            "refunds",
            "fulfilment_requests",
            "collection",
        ]
        read_only_fields = fields


class CreateOrderItemInputSerializer(serializers.Serializer):
    food_item_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)


class CreateOrderSerializer(serializers.Serializer):
    location_id = serializers.IntegerField(required=False)
    location_code = serializers.CharField(required=False)
    items = CreateOrderItemInputSerializer(many=True, required=False)
    use_cart = serializers.BooleanField(default=True)
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    idempotency_key = serializers.CharField(required=False, allow_blank=True, max_length=128)

    def validate(self, attrs):
        loc_id = attrs.get("location_id")
        loc_code = attrs.get("location_code")
        if loc_id is not None:
            location = CanteenLocation.objects.filter(id=loc_id, is_active=True).first()
        elif loc_code:
            location = CanteenLocation.objects.filter(code__iexact=loc_code.strip(), is_active=True).first()
        else:
            raise serializers.ValidationError({"location": "Collection location is required."})
        if location is None:
            raise serializers.ValidationError({"location": "Invalid or inactive canteen location."})
        attrs["location"] = location
        return attrs


class PaymentInitiateSerializer(serializers.Serializer):
    order_id = serializers.IntegerField()
    gateway_mode = serializers.ChoiceField(
        choices=Payment.GatewayMode.choices,
        default=Payment.GatewayMode.SIMULATED,
    )
    idempotency_key = serializers.CharField(required=False, allow_blank=True, max_length=128)


class PaymentVerifySerializer(serializers.Serializer):
    payment_reference = serializers.CharField(max_length=64)
    outcome = serializers.ChoiceField(choices=["SUCCESS", "FAILED"], default="SUCCESS")
    gateway_transaction_id = serializers.CharField(required=False, allow_blank=True, max_length=128)
    failure_reason = serializers.CharField(required=False, allow_blank=True, default="")


class RefundCreateSerializer(serializers.Serializer):
    order_id = serializers.IntegerField()
    amount = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0.01"))
    refund_type = serializers.ChoiceField(choices=Refund.RefundType.choices)
    reason = serializers.ChoiceField(choices=Refund.RefundReason.choices)
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class DispatchBatchItemSerializer(serializers.ModelSerializer):
    order_number = serializers.CharField(source="order.order_number", read_only=True)
    order_status = serializers.CharField(source="order.status", read_only=True)
    customer_username = serializers.CharField(source="order.customer.username", read_only=True)
    total_amount = serializers.DecimalField(
        source="order.total_amount", max_digits=10, decimal_places=2, read_only=True
    )

    class Meta:
        model = DispatchBatchItem
        fields = [
            "id",
            "order",
            "order_number",
            "order_status",
            "customer_username",
            "total_amount",
            "is_active",
            "received_status",
            "added_at",
            "notes",
        ]


class DispatchBatchSerializer(serializers.ModelSerializer):
    target_location_code = serializers.CharField(source="target_location.code", read_only=True)
    target_location_name = serializers.CharField(source="target_location.name", read_only=True)
    items = DispatchBatchItemSerializer(many=True, read_only=True)

    class Meta:
        model = DispatchBatch
        fields = [
            "id",
            "batch_code",
            "target_location",
            "target_location_code",
            "target_location_name",
            "scheduled_arrival_at",
            "status",
            "delivery_fee",
            "dispatched_at",
            "arrived_at",
            "received_at",
            "notes",
            "created_at",
            "items",
        ]
        read_only_fields = fields


class DispatchBatchCreateSerializer(serializers.Serializer):
    target_location_id = serializers.IntegerField(required=False)
    target_location_code = serializers.CharField(required=False)
    order_ids = serializers.ListField(child=serializers.IntegerField(), min_length=1)
    scheduled_arrival_at = serializers.DateTimeField(required=False)
    notes = serializers.CharField(required=False, allow_blank=True, default="")

    def validate(self, attrs):
        loc_id = attrs.get("target_location_id")
        loc_code = attrs.get("target_location_code")
        if loc_id is not None:
            location = CanteenLocation.objects.filter(id=loc_id, is_active=True).first()
        elif loc_code:
            location = CanteenLocation.objects.filter(code__iexact=loc_code.strip(), is_active=True).first()
        else:
            raise serializers.ValidationError({"target_location": "Target mini-canteen location is required."})
        if location is None:
            raise serializers.ValidationError({"target_location": "Target location not found."})
        attrs["target_location"] = location
        return attrs


class CollectionVerifySerializer(serializers.Serializer):
    order_id = serializers.IntegerField(required=False)
    order_number = serializers.CharField(required=False, allow_blank=False)
    pin = serializers.CharField(min_length=4, max_length=12)

    def validate(self, attrs):
        if attrs.get("order_id") is None and not attrs.get("order_number"):
            raise serializers.ValidationError("Either order_id or order_number is required.")
        return attrs


class FulfilmentAdjustmentInputSerializer(serializers.Serializer):
    order_item_id = serializers.IntegerField()
    fulfilled_quantity = serializers.IntegerField(min_value=0)


class FulfilmentRequestCreateSerializer(serializers.Serializer):
    order_id = serializers.IntegerField()
    reason = serializers.CharField(required=False, allow_blank=True, default="")
    items = FulfilmentAdjustmentInputSerializer(many=True, min_length=1)


class FulfilmentRespondSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=["APPROVE", "REJECT"])


class CanteenAuditLogSerializer(serializers.ModelSerializer):
    actor_username = serializers.CharField(source="actor.username", read_only=True, default="SYSTEM")
    location_code = serializers.CharField(source="location.code", read_only=True, default=None)

    class Meta:
        model = CanteenAuditLog
        fields = [
            "id",
            "actor_username",
            "actor_role",
            "action",
            "target_model",
            "target_id",
            "location_code",
            "metadata",
            "ip_address",
            "created_at",
        ]


class CanteenNotificationSerializer(serializers.ModelSerializer):
    order_number = serializers.CharField(source="order.order_number", read_only=True)
    order_status = serializers.CharField(source="order.status", read_only=True)
    location_code = serializers.CharField(source="location.code", read_only=True)
    location_name = serializers.CharField(source="location.name", read_only=True)

    class Meta:
        model = CanteenNotification
        fields = [
            "id",
            "order",
            "order_number",
            "order_status",
            "location",
            "location_code",
            "location_name",
            "title",
            "message",
            "is_read",
            "read_at",
            "created_at",
        ]
        read_only_fields = fields
