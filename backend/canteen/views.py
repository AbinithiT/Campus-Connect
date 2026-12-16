"""DRF views for the CampusConnect Canteen & Payments module."""

from decimal import Decimal

from django.db import transaction
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import UserRole
from canteen.audit import record_audit_log
from canteen.models import (
    CanteenAuditLog,
    CanteenLocation,
    CanteenNotification,
    Cart,
    CartItem,
    DispatchBatch,
    FoodCategory,
    FoodItem,
    FulfilmentRequest,
    MenuAvailability,
    Order,
    Payment,
    Refund,
)
from canteen.permissions import (
    IsAnyCanteenOperator,
    IsCampusCustomer,
    IsMainCanteenOperator,
    assert_operator_location_access,
)
from canteen.serializers import (
    CanteenAuditLogSerializer,
    CanteenLocationSerializer,
    CanteenNotificationSerializer,
    CartSerializer,
    CollectionVerifySerializer,
    CreateOrderSerializer,
    DispatchBatchCreateSerializer,
    DispatchBatchSerializer,
    FoodCategorySerializer,
    FoodItemSerializer,
    FulfilmentRequestCreateSerializer,
    FulfilmentRequestSerializer,
    FulfilmentRespondSerializer,
    LocationAvailabilityUpdateSerializer,
    OrderSerializer,
    PaymentInitiateSerializer,
    PaymentSerializer,
    PaymentVerifySerializer,
    RefundCreateSerializer,
    RefundSerializer,
)
from canteen.services.operations import (
    create_dispatch_batch,
    expire_fulfilment_request_if_needed,
    mark_batch_arrived,
    mark_batch_dispatched,
    receive_dispatch_batch,
    request_partial_fulfilment,
    respond_to_partial_fulfilment,
    verify_collection_pin,
)
from canteen.services.ordering import (
    add_item_to_cart,
    create_order,
    get_or_create_user_cart,
    is_food_item_available_at_location,
    set_cart_location,
)
from canteen.services.payments import create_refund, initiate_payment, verify_payment


class CanteenLocationListView(generics.ListAPIView):
    """List active canteen collection locations with real-time IST cutoff status."""

    serializer_class = CanteenLocationSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        return CanteenLocation.objects.filter(is_active=True).order_by("id")


class FoodCategoryListCreateView(generics.ListCreateAPIView):
    """List food categories (all authenticated) or create category (Main Canteen Operator)."""

    serializer_class = FoodCategorySerializer
    pagination_class = None

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsMainCanteenOperator()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        qs = FoodCategory.objects.all()
        if not getattr(self.request.user, "is_any_canteen_operator", False):
            qs = qs.filter(is_active=True)
        return qs

    def perform_create(self, serializer):
        category = serializer.save()
        record_audit_log(
            actor=self.request.user,
            action="CATEGORY_CREATED",
            target_model="FoodCategory",
            target_id=category.id,
            metadata={"name": category.name},
            request=self.request,
        )


class FoodCategoryDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Retrieve, update, or deactivate food categories (Main Canteen Operator only)."""

    serializer_class = FoodCategorySerializer
    queryset = FoodCategory.objects.all()

    def get_permissions(self):
        if self.request.method == "GET":
            return [permissions.IsAuthenticated()]
        return [IsMainCanteenOperator()]

    def perform_update(self, serializer):
        category = serializer.save()
        record_audit_log(
            actor=self.request.user,
            action="CATEGORY_UPDATED",
            target_model="FoodCategory",
            target_id=category.id,
            metadata={"name": category.name, "is_active": category.is_active},
            request=self.request,
        )

    def perform_destroy(self, instance):
        # Soft-deactivate if referenced by existing items instead of breaking historical integrity
        if instance.items.exists():
            instance.is_active = False
            instance.save(update_fields=["is_active", "updated_at"])
        else:
            instance.delete()


class MenuPagination(PageNumberPagination):
    page_size = 50
    page_size_query_param = "page_size"
    max_page_size = 100


class FoodMenuListCreateView(generics.ListCreateAPIView):
    """
    List menu items (location-filtered for students/staff, full catalog for operators)
    and create new food items (Main Canteen Operator only).
    """

    serializer_class = FoodItemSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    pagination_class = MenuPagination

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsMainCanteenOperator()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        qs = (
            FoodItem.objects.select_related("category")
            .prefetch_related("location_availabilities__location")
            .all()
        )
        category_id = self.request.query_params.get("category")
        if category_id:
            qs = qs.filter(category_id=category_id)

        search = self.request.query_params.get("search")
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(description__icontains=search))

        location_param = (
            self.request.query_params.get("location")
            or self.request.query_params.get("location_code")
        )

        user = self.request.user
        is_operator = getattr(user, "is_any_canteen_operator", False)

        if not is_operator:
            qs = qs.filter(is_enabled=True, is_available=True, category__is_active=True)
            if location_param:
                loc_filter = (
                    Q(location_availabilities__location_id=int(location_param))
                    if location_param.isdigit()
                    else Q(location_availabilities__location__code__iexact=location_param)
                )
                qs = qs.filter(loc_filter, location_availabilities__is_available=True).distinct()
        elif location_param:
            if location_param.isdigit():
                qs = qs.filter(location_availabilities__location_id=int(location_param)).distinct()
            else:
                qs = qs.filter(location_availabilities__location__code__iexact=location_param).distinct()

        return qs

    @transaction.atomic
    def perform_create(self, serializer):
        available_codes = serializer.validated_data.pop("available_location_codes", None)
        food_item = serializer.save(created_by=self.request.user)

        locations = list(CanteenLocation.objects.filter(is_active=True))
        if available_codes is not None:
            normalized_codes = {c.strip().upper() for c in available_codes}
        else:
            normalized_codes = {loc.code for loc in locations}

        MenuAvailability.objects.bulk_create(
            [
                MenuAvailability(
                    food_item=food_item,
                    location=loc,
                    is_available=(loc.code in normalized_codes),
                    updated_by=self.request.user,
                )
                for loc in locations
            ]
        )

        record_audit_log(
            actor=self.request.user,
            action="FOOD_ITEM_CREATED",
            target_model="FoodItem",
            target_id=food_item.id,
            metadata={"name": food_item.name, "price": str(food_item.price)},
            request=self.request,
        )


class FoodMenuDetailView(generics.RetrieveUpdateAPIView):
    """Retrieve or update a food item (Main Canteen Operator only for edits)."""

    serializer_class = FoodItemSerializer
    queryset = FoodItem.objects.select_related("category").prefetch_related(
        "location_availabilities__location"
    )
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_permissions(self):
        if self.request.method == "GET":
            return [permissions.IsAuthenticated()]
        return [IsMainCanteenOperator()]

    def perform_update(self, serializer):
        serializer.validated_data.pop("available_location_codes", None)
        food_item = serializer.save()
        record_audit_log(
            actor=self.request.user,
            action="FOOD_ITEM_UPDATED",
            target_model="FoodItem",
            target_id=food_item.id,
            metadata={
                "name": food_item.name,
                "price": str(food_item.price),
                "is_enabled": food_item.is_enabled,
                "is_available": food_item.is_available,
            },
            request=self.request,
        )


class FoodMenuLocationAvailabilityView(APIView):
    """Update manual availability for a food item at a specific canteen location."""

    permission_classes = [IsAnyCanteenOperator]

    def patch(self, request, pk: int):
        food_item = get_object_or_404(FoodItem, id=pk)
        serializer = LocationAvailabilityUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        location = serializer.validated_data["location"]
        is_available = serializer.validated_data["is_available"]

        if (
            request.user.is_mini_canteen_operator
            and not request.user.is_canteen_operator
            and location.id not in request.user.get_active_canteen_location_ids()
        ):
            raise PermissionDenied(
                "Mini-Canteen Operators can only modify menu availability for their assigned location."
            )

        availability, _ = MenuAvailability.objects.update_or_create(
            food_item=food_item,
            location=location,
            defaults={"is_available": is_available, "updated_by": request.user},
        )
        record_audit_log(
            actor=request.user,
            action="AVAILABILITY_UPDATED",
            target_model="MenuAvailability",
            target_id=availability.id,
            location=location,
            metadata={"food_item": food_item.name, "is_available": is_available},
            request=request,
        )
        return Response(
            FoodItemSerializer(food_item, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )


class CartView(APIView):
    """Retrieve or clear the authenticated student/staff shopping cart."""

    permission_classes = [IsCampusCustomer]

    def get(self, request):
        cart = get_or_create_user_cart(request.user)
        return Response(CartSerializer(cart, context={"request": request}).data)

    def delete(self, request):
        cart = get_or_create_user_cart(request.user)
        cart.items.all().delete()
        return Response(CartSerializer(cart, context={"request": request}).data)


class CartLocationView(APIView):
    """Select collection location on the shopping cart."""

    permission_classes = [IsCampusCustomer]

    def patch(self, request):
        loc_id = request.data.get("location_id")
        loc_code = request.data.get("location_code")
        if loc_id:
            location = CanteenLocation.objects.filter(id=loc_id, is_active=True).first()
        elif loc_code:
            location = CanteenLocation.objects.filter(code__iexact=str(loc_code).strip(), is_active=True).first()
        else:
            raise ValidationError({"location": "location_id or location_code is required."})
        if location is None:
            raise ValidationError({"location": "Selected canteen location not found."})

        cart, removed_items = set_cart_location(user=request.user, location=location)
        payload = CartSerializer(cart, context={"request": request}).data
        payload["removed_unavailable_items"] = removed_items
        return Response(payload)


class CartItemAddView(APIView):
    """Add an item to the shopping cart."""

    permission_classes = [IsCampusCustomer]

    def post(self, request):
        raw_food_id = request.data.get("food_item_id")
        try:
            food_item_id = int(raw_food_id)
        except (TypeError, ValueError) as exc:
            raise ValidationError({"food_item_id": "Valid food_item_id is required."}) from exc

        try:
            quantity = int(request.data.get("quantity", 1))
        except (TypeError, ValueError) as exc:
            raise ValidationError({"quantity": "Quantity must be a positive integer."}) from exc

        location_id = request.data.get("location_id")
        location_code = request.data.get("location_code")

        food_item = get_object_or_404(FoodItem, id=food_item_id)
        location = None
        if location_id:
            location = get_object_or_404(CanteenLocation, id=location_id, is_active=True)
        elif location_code:
            location = get_object_or_404(CanteenLocation, code__iexact=str(location_code).strip(), is_active=True)

        cart = add_item_to_cart(
            user=request.user,
            food_item=food_item,
            quantity=quantity,
            location=location,
        )
        return Response(CartSerializer(cart, context={"request": request}).data, status=status.HTTP_201_CREATED)


class CartItemDetailView(APIView):
    """Update quantity or remove a line item from the authenticated user's cart."""

    permission_classes = [IsCampusCustomer]

    def patch(self, request, item_id: int):
        cart = get_or_create_user_cart(request.user)
        cart_item = get_object_or_404(CartItem, id=item_id, cart=cart)
        try:
            quantity = int(request.data.get("quantity"))
        except (TypeError, ValueError) as exc:
            raise ValidationError({"quantity": "Quantity must be an integer."}) from exc

        if quantity < 1:
            cart_item.delete()
        else:
            if cart.location is not None and not is_food_item_available_at_location(
                cart_item.food_item, cart.location
            ):
                raise ValidationError(
                    {
                        "food_item": (
                            f"{cart_item.food_item.name} is not available at {cart.location.name}."
                        )
                    }
                )
            cart_item.quantity = quantity
            cart_item.save(update_fields=["quantity"])
        return Response(CartSerializer(cart, context={"request": request}).data)

    def delete(self, request, item_id: int):
        cart = get_or_create_user_cart(request.user)
        cart_item = get_object_or_404(CartItem, id=item_id, cart=cart)
        cart_item.delete()
        return Response(CartSerializer(cart, context={"request": request}).data)


class OrderListCreateView(generics.ListCreateAPIView):
    """
    GET: List orders scoped by role (customer own orders, mini-canteen own location, main canteen all).
    POST: Place a new order (Students/Staff only) with IST cutoff and price snapshot validation.
    """

    serializer_class = OrderSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsCampusCustomer()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        user = self.request.user
        qs = (
            Order.objects.select_related("customer", "location", "collection", "collection__verified_by")
            .prefetch_related("items", "payments", "refunds", "fulfilment_requests")
            .all()
        )
        if user.is_canteen_operator:
            loc = self.request.query_params.get("location")
            if loc:
                qs = qs.filter(location_id=int(loc)) if loc.isdigit() else qs.filter(location__code__iexact=loc)
        elif user.is_mini_canteen_operator:
            qs = qs.filter(location_id__in=user.get_active_canteen_location_ids())
        elif user.can_place_canteen_order:
            qs = qs.filter(customer=user)
        else:
            return Order.objects.none()

        status_filter = self.request.query_params.get("status")
        if status_filter:
            qs = qs.filter(status=status_filter)
        return qs

    def create(self, request, *args, **kwargs):
        serializer = CreateOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        order, created = create_order(
            customer=request.user,
            location=serializer.validated_data["location"],
            items_payload=serializer.validated_data.get("items"),
            use_cart=serializer.validated_data.get("use_cart", True),
            notes=serializer.validated_data.get("notes", ""),
            idempotency_key=serializer.validated_data.get("idempotency_key"),
            request=request,
        )
        output = OrderSerializer(order, context={"request": request}).data
        return Response(
            output,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class OrderDetailView(generics.RetrieveAPIView):
    """Retrieve a single order with strict ownership / location RBAC."""

    serializer_class = OrderSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        order = get_object_or_404(
            Order.objects.select_related("customer", "location", "collection", "collection__verified_by")
            .prefetch_related("items", "payments", "refunds", "fulfilment_requests"),
            id=self.kwargs["pk"],
        )
        user = self.request.user
        if user.is_canteen_operator:
            return order
        if user.is_mini_canteen_operator:
            if order.location_id not in user.get_active_canteen_location_ids():
                raise PermissionDenied("You cannot access orders for another canteen location.")
            return order
        if user.can_place_canteen_order and order.customer_id == user.id:
            return order
        raise PermissionDenied("You are not authorized to view this order.")

    def delete(self, request, *args, **kwargs):
        return Response(
            {"detail": "Customer order cancellation is not permitted under CampusConnect policy."},
            status=status.HTTP_403_FORBIDDEN,
        )


class OrderCancelBlockedView(APIView):
    """Explicitly reject customer order cancellation attempts."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk: int):
        return Response(
            {"detail": "Customer order cancellation is not permitted under CampusConnect policy."},
            status=status.HTTP_403_FORBIDDEN,
        )


class OrderStatusUpdateView(APIView):
    """Allow authorized canteen operators to advance order preparation/readiness status."""

    permission_classes = [IsAnyCanteenOperator]

    ALLOWED_TRANSITIONS = {
        Order.OrderStatus.CONFIRMED: {Order.OrderStatus.PREPARING, Order.OrderStatus.READY_FOR_COLLECTION},
        Order.OrderStatus.PREPARING: {Order.OrderStatus.READY_FOR_COLLECTION},
        Order.OrderStatus.ARRIVED_AT_MINI_CANTEEN: {Order.OrderStatus.READY_FOR_COLLECTION},
    }

    def patch(self, request, pk: int):
        with transaction.atomic():
            order = get_object_or_404(Order.objects.select_for_update().select_related("location"), id=pk)
            if not assert_operator_location_access(request.user, order.location_id):
                raise PermissionDenied("You are not authorized for this order's location.")

            target_status = request.data.get("status")
            allowed = self.ALLOWED_TRANSITIONS.get(order.status, set())
            if target_status not in allowed:
                raise ValidationError(
                    {"status": f"Cannot transition order from '{order.status}' to '{target_status}'."}
                )

            # Mini-canteen orders must go through dispatch before becoming READY_FOR_COLLECTION unless already arrived
            if (
                order.location.location_type == CanteenLocation.LocationType.MINI
                and target_status == Order.OrderStatus.READY_FOR_COLLECTION
                and order.status != Order.OrderStatus.ARRIVED_AT_MINI_CANTEEN
            ):
                raise ValidationError(
                    {"status": "Mini-canteen orders must be dispatched and received before collection."}
                )

            order.status = target_status
            order.save(update_fields=["status", "updated_at"])
            record_audit_log(
                actor=request.user,
                action="ORDER_STATUS_UPDATED",
                target_model="Order",
                target_id=order.id,
                location=order.location,
                metadata={"order_number": order.order_number, "new_status": target_status},
                request=request,
            )
        return Response(OrderSerializer(order, context={"request": request}).data)


class PaymentListView(generics.ListAPIView):
    """List payments scoped by role."""

    serializer_class = PaymentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        qs = Payment.objects.select_related("order", "order__location").all()
        if user.is_canteen_operator:
            return qs
        if user.is_mini_canteen_operator:
            return qs.filter(order__location_id__in=user.get_active_canteen_location_ids())
        if user.can_place_canteen_order:
            return qs.filter(order__customer=user)
        return Payment.objects.none()


class PaymentInitiateView(APIView):
    """Initiate a simulated/test-mode payment within the 5-minute grace period."""

    permission_classes = [IsCampusCustomer]

    def post(self, request):
        serializer = PaymentInitiateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payment, created = initiate_payment(
            order_id=serializer.validated_data["order_id"],
            customer=request.user,
            gateway_mode=serializer.validated_data["gateway_mode"],
            idempotency_key=serializer.validated_data.get("idempotency_key") or None,
            request=request,
        )
        return Response(
            {
                "payment": PaymentSerializer(payment).data,
                "created": created,
            },
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class PaymentVerifyView(APIView):
    """Idempotent backend payment verification endpoint."""

    permission_classes = [IsCampusCustomer]

    def post(self, request):
        serializer = PaymentVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payment, already_verified, expired = verify_payment(
            payment_reference=serializer.validated_data["payment_reference"],
            customer=request.user,
            outcome=serializer.validated_data["outcome"],
            gateway_transaction_id=serializer.validated_data.get("gateway_transaction_id") or None,
            failure_reason=serializer.validated_data.get("failure_reason", ""),
            request=request,
        )
        if expired:
            return Response(
                {
                    "detail": "Payment grace period (5 minutes) has expired.",
                    "payment": PaymentSerializer(payment).data,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        order = Order.objects.select_related("location", "collection").prefetch_related("items").get(
            id=payment.order_id
        )
        return Response(
            {
                "already_verified": already_verified,
                "payment": PaymentSerializer(payment).data,
                "order": OrderSerializer(order, context={"request": request}).data,
            },
            status=status.HTTP_200_OK,
        )


class RefundListCreateView(generics.ListCreateAPIView):
    """List refunds (role-scoped) or process operator-initiated refund (Main Canteen Operator)."""

    serializer_class = RefundSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsMainCanteenOperator()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        user = self.request.user
        qs = Refund.objects.select_related("order", "payment", "initiated_by").all()
        if user.is_canteen_operator:
            return qs
        if user.is_mini_canteen_operator:
            return qs.filter(order__location_id__in=user.get_active_canteen_location_ids())
        if user.can_place_canteen_order:
            return qs.filter(order__customer=user)
        return Refund.objects.none()

    def create(self, request, *args, **kwargs):
        serializer = RefundCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = get_object_or_404(Order, id=serializer.validated_data["order_id"])

        with transaction.atomic():
            refund = create_refund(
                order=order,
                amount=serializer.validated_data["amount"],
                refund_type=serializer.validated_data["refund_type"],
                reason=serializer.validated_data["reason"],
                initiated_by=request.user,
                notes=serializer.validated_data.get("notes", ""),
                request=request,
            )
            if serializer.validated_data["refund_type"] == Refund.RefundType.FULL:
                order.status = Order.OrderStatus.CANCELLED
                order.cancelled_at = timezone.now()
                order.cancellation_reason = serializer.validated_data.get("notes") or "Cancelled with full refund."
                order.save(update_fields=["status", "cancelled_at", "cancellation_reason", "updated_at"])

        return Response(RefundSerializer(refund).data, status=status.HTTP_201_CREATED)


class DispatchBatchListCreateView(generics.ListCreateAPIView):
    """List dispatch batches or create a FREE dispatch batch for MCA/SNH mini-canteens."""

    serializer_class = DispatchBatchSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsMainCanteenOperator()]
        return [IsAnyCanteenOperator()]

    def get_queryset(self):
        user = self.request.user
        qs = DispatchBatch.objects.select_related("target_location").prefetch_related("items__order__customer")
        if user.is_mini_canteen_operator and not user.is_canteen_operator:
            qs = qs.filter(target_location_id__in=user.get_active_canteen_location_ids())
        return qs

    def create(self, request, *args, **kwargs):
        serializer = DispatchBatchCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        batch = create_dispatch_batch(
            target_location=serializer.validated_data["target_location"],
            order_ids=serializer.validated_data["order_ids"],
            created_by=request.user,
            scheduled_arrival_at=serializer.validated_data.get("scheduled_arrival_at"),
            notes=serializer.validated_data.get("notes", ""),
            request=request,
        )
        return Response(DispatchBatchSerializer(batch).data, status=status.HTTP_201_CREATED)


class DispatchBatchDetailView(generics.RetrieveAPIView):
    serializer_class = DispatchBatchSerializer
    permission_classes = [IsAnyCanteenOperator]

    def get_object(self):
        batch = get_object_or_404(
            DispatchBatch.objects.select_related("target_location").prefetch_related("items__order__customer"),
            id=self.kwargs["pk"],
        )
        if not assert_operator_location_access(self.request.user, batch.target_location_id):
            raise PermissionDenied("You cannot access dispatch batches for another mini-canteen.")
        return batch


class DispatchBatchDispatchView(APIView):
    permission_classes = [IsMainCanteenOperator]

    def post(self, request, pk: int):
        batch = mark_batch_dispatched(batch_id=pk, operator=request.user, request=request)
        return Response(DispatchBatchSerializer(batch).data)


class DispatchBatchArriveView(APIView):
    permission_classes = [IsAnyCanteenOperator]

    def post(self, request, pk: int):
        batch = mark_batch_arrived(batch_id=pk, operator=request.user, request=request)
        return Response(DispatchBatchSerializer(batch).data)


class DispatchBatchReceiveView(APIView):
    permission_classes = [IsAnyCanteenOperator]

    def post(self, request, pk: int):
        batch = receive_dispatch_batch(
            batch_id=pk,
            operator=request.user,
            item_updates=request.data.get("items"),
            request=request,
        )
        return Response(DispatchBatchSerializer(batch).data)


class CollectionPinVerifyView(APIView):
    """Verify single-use Collection PIN on the backend and mark order COMPLETED."""

    permission_classes = [IsAnyCanteenOperator]

    def post(self, request):
        serializer = CollectionVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        collection, success, error_message = verify_collection_pin(
            operator=request.user,
            pin=serializer.validated_data["pin"],
            order_id=serializer.validated_data.get("order_id"),
            order_number=serializer.validated_data.get("order_number"),
            request=request,
        )
        if not success:
            http_status = (
                status.HTTP_409_CONFLICT
                if collection.is_collected
                else status.HTTP_400_BAD_REQUEST
            )
            return Response({"detail": error_message}, status=http_status)

        order = Order.objects.select_related("location", "collection", "collection__verified_by").get(
            id=collection.order_id
        )
        return Response(
            {
                "detail": "Collection verified successfully.",
                "order": OrderSerializer(order, context={"request": request}).data,
            },
            status=status.HTTP_200_OK,
        )


class FulfilmentRequestListView(generics.ListAPIView):
    serializer_class = FulfilmentRequestSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        qs = FulfilmentRequest.objects.select_related("order", "requested_by")
        if user.is_canteen_operator:
            return qs
        if user.is_mini_canteen_operator:
            return qs.filter(order__location_id__in=user.get_active_canteen_location_ids())
        if user.can_place_canteen_order:
            return qs.filter(order__customer=user)
        return FulfilmentRequest.objects.none()


class FulfilmentRequestCreateView(APIView):
    permission_classes = [IsMainCanteenOperator]

    def post(self, request):
        serializer = FulfilmentRequestCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        fulfilment_req = request_partial_fulfilment(
            order_id=serializer.validated_data["order_id"],
            operator=request.user,
            items_adjustments=serializer.validated_data["items"],
            reason=serializer.validated_data.get("reason", ""),
            request=request,
        )
        return Response(FulfilmentRequestSerializer(fulfilment_req).data, status=status.HTTP_201_CREATED)


class FulfilmentRespondView(APIView):
    permission_classes = [IsCampusCustomer]

    def post(self, request, pk: int):
        serializer = FulfilmentRespondSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        fulfilment_req, timed_out = respond_to_partial_fulfilment(
            fulfilment_id=pk,
            customer=request.user,
            decision=serializer.validated_data["decision"],
            request=request,
        )
        if timed_out:
            return Response(
                {
                    "detail": "Partial fulfilment approval window (5 minutes) expired. Order cancelled with full refund.",
                    "fulfilment_request": FulfilmentRequestSerializer(fulfilment_req).data,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(FulfilmentRequestSerializer(fulfilment_req).data, status=status.HTTP_200_OK)


class FulfilmentExpireCheckView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk: int):
        fulfilment_req = get_object_or_404(FulfilmentRequest.objects.select_related("order"), id=pk)
        user = request.user
        is_owner = user.can_place_canteen_order and fulfilment_req.order.customer_id == user.id
        is_operator = user.is_any_canteen_operator and assert_operator_location_access(
            user, fulfilment_req.order.location_id
        )
        if not (is_owner or is_operator):
            raise PermissionDenied("Not authorized for this fulfilment request.")

        expired = expire_fulfilment_request_if_needed(fulfilment_req, actor=user, request=request)
        fulfilment_req.refresh_from_db()
        return Response(
            {
                "expired": expired,
                "fulfilment_request": FulfilmentRequestSerializer(fulfilment_req).data,
            }
        )


class DashboardSummaryView(APIView):
    """Operational metrics for Main Canteen Dashboard and Mini-Canteen Dashboard."""

    permission_classes = [IsAnyCanteenOperator]

    def get(self, request):
        user = request.user
        orders_qs = Order.objects.all()
        payments_qs = Payment.objects.all()
        refunds_qs = Refund.objects.filter(status=Refund.RefundStatus.PROCESSED)
        availability_qs = MenuAvailability.objects.all()

        scoped_location = None
        if user.is_mini_canteen_operator and not user.is_canteen_operator:
            loc_ids = user.get_active_canteen_location_ids()
            scoped_location = CanteenLocation.objects.filter(id__in=loc_ids).first()
            orders_qs = orders_qs.filter(location_id__in=loc_ids)
            payments_qs = payments_qs.filter(order__location_id__in=loc_ids)
            refunds_qs = refunds_qs.filter(order__location_id__in=loc_ids)
            availability_qs = availability_qs.filter(location_id__in=loc_ids)
        else:
            loc_param = request.query_params.get("location")
            if loc_param:
                scoped_location = (
                    CanteenLocation.objects.filter(id=int(loc_param)).first()
                    if loc_param.isdigit()
                    else CanteenLocation.objects.filter(code__iexact=loc_param).first()
                )
                if scoped_location:
                    orders_qs = orders_qs.filter(location=scoped_location)
                    payments_qs = payments_qs.filter(order__location=scoped_location)
                    refunds_qs = refunds_qs.filter(order__location=scoped_location)
                    availability_qs = availability_qs.filter(location=scoped_location)

        counts = orders_qs.aggregate(
            total_orders=Count("id"),
            pending_orders=Count("id", filter=Q(status=Order.OrderStatus.PENDING_PAYMENT)),
            confirmed_orders=Count("id", filter=Q(status=Order.OrderStatus.CONFIRMED)),
            preparing_orders=Count("id", filter=Q(status=Order.OrderStatus.PREPARING)),
            dispatched_orders=Count("id", filter=Q(status=Order.OrderStatus.DISPATCHED)),
            ready_for_collection_orders=Count(
                "id",
                filter=Q(
                    status__in=[
                        Order.OrderStatus.READY_FOR_COLLECTION,
                        Order.OrderStatus.ARRIVED_AT_MINI_CANTEEN,
                    ]
                ),
            ),
            completed_orders=Count("id", filter=Q(status=Order.OrderStatus.COMPLETED)),
            cancelled_orders=Count("id", filter=Q(status=Order.OrderStatus.CANCELLED)),
        )

        total_collected = (
            payments_qs.filter(status=Payment.PaymentStatus.SUCCESS).aggregate(total=Sum("amount"))[
                "total"
            ]
            or Decimal("0.00")
        )
        total_refunded = refunds_qs.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        net_revenue = (total_collected - total_refunded).quantize(Decimal("0.01"))

        payment_counts = payments_qs.aggregate(
            successful_payments=Count("id", filter=Q(status=Payment.PaymentStatus.SUCCESS)),
            pending_payments=Count("id", filter=Q(status=Payment.PaymentStatus.PENDING)),
            failed_payments=Count("id", filter=Q(status=Payment.PaymentStatus.FAILED)),
        )

        menu_counts = availability_qs.aggregate(
            configured_slots=Count("id"),
            available_slots=Count("id", filter=Q(is_available=True, food_item__is_enabled=True, food_item__is_available=True)),
        )

        return Response(
            {
                "scope": scoped_location.code if scoped_location else "ALL",
                "orders": counts,
                "payments": {
                    "total_collected": f"{total_collected:.2f}",
                    "total_refunded": f"{total_refunded:.2f}",
                    "net_revenue": f"{net_revenue:.2f}",
                    **payment_counts,
                },
                "menu_availability": {
                    "total_master_items": FoodItem.objects.count(),
                    "enabled_master_items": FoodItem.objects.filter(is_enabled=True, is_available=True).count(),
                    **menu_counts,
                },
            }
        )


class CanteenAuditLogListView(generics.ListAPIView):
    serializer_class = CanteenAuditLogSerializer
    permission_classes = [IsMainCanteenOperator]
    queryset = CanteenAuditLog.objects.select_related("actor", "location").all()


class CanteenNotificationListView(APIView):
    """Return confirmed-order notifications scoped to the operator's authorized location."""

    permission_classes = [IsAnyCanteenOperator]

    def get(self, request):
        qs = CanteenNotification.objects.select_related("order", "location").all()
        if request.user.is_mini_canteen_operator and not request.user.is_canteen_operator:
            qs = qs.filter(location_id__in=request.user.get_active_canteen_location_ids())
        unread_count = qs.filter(is_read=False).count()
        recent = qs[:30]
        return Response(
            {
                "unread_count": unread_count,
                "notifications": CanteenNotificationSerializer(recent, many=True).data,
            }
        )


class CanteenNotificationMarkReadView(APIView):
    """Mark a single notification as read."""

    permission_classes = [IsAnyCanteenOperator]

    def post(self, request, pk: int):
        notification = get_object_or_404(CanteenNotification, id=pk)
        if not assert_operator_location_access(request.user, notification.location_id):
            raise PermissionDenied("You cannot access notifications for another location.")
        if not notification.is_read:
            notification.is_read = True
            notification.read_by = request.user
            notification.read_at = timezone.now()
            notification.save(update_fields=["is_read", "read_by", "read_at"])
        return Response(CanteenNotificationSerializer(notification).data)


class CanteenNotificationMarkAllReadView(APIView):
    """Mark all scoped unread notifications as read."""

    permission_classes = [IsAnyCanteenOperator]

    def post(self, request):
        qs = CanteenNotification.objects.filter(is_read=False)
        if request.user.is_mini_canteen_operator and not request.user.is_canteen_operator:
            qs = qs.filter(location_id__in=request.user.get_active_canteen_location_ids())
        updated = qs.update(is_read=True, read_by=request.user, read_at=timezone.now())
        return Response({"marked_read": updated}, status=status.HTTP_200_OK)
