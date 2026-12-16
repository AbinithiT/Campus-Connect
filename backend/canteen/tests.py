"""Comprehensive timezone-aware automated tests for the CampusConnect Canteen & Payments module."""

from datetime import datetime, timedelta
from decimal import Decimal
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import UserRole
from canteen.models import (
    CanteenLocation,
    CanteenNotification,
    Collection,
    DispatchBatch,
    DispatchBatchItem,
    FoodCategory,
    FoodItem,
    FulfilmentRequest,
    MenuAvailability,
    Order,
    Payment,
    Refund,
)
from canteen.security import decrypt_collection_pin

User = get_user_model()
IST = ZoneInfo("Asia/Kolkata")


class CanteenModuleTestSuite(APITestCase):
    """End-to-end API, RBAC, concurrency/idempotency, and timezone-aware tests."""

    def setUp(self):
        self.main_loc = CanteenLocation.objects.get(code=CanteenLocation.LocationCode.MAIN)
        self.mca_loc = CanteenLocation.objects.get(code=CanteenLocation.LocationCode.MCA)
        self.snh_loc = CanteenLocation.objects.get(code=CanteenLocation.LocationCode.SNH)

        self.password = "KecCampus#2026"

        self.student = User.objects.create_user(
            username="student_ece",
            email="student_ece@kongu.edu",
            full_name="Karthik R",
            password=self.password,
            role=UserRole.STUDENT,
        )
        self.staff = User.objects.create_user(
            username="staff_cse",
            email="staff_cse@kongu.edu",
            full_name="Prof. Meena",
            password=self.password,
            role=UserRole.STAFF,
        )
        self.canteen_operator = User.objects.create_user(
            username="main_canteen_op",
            email="canteen@kongu.edu",
            full_name="Main Canteen Admin",
            password=self.password,
            role=UserRole.CANTEEN_OPERATOR,
            assigned_canteen_location=self.main_loc,
        )
        self.mca_operator = User.objects.create_user(
            username="mca_canteen_op",
            email="mca.op@kongu.edu",
            full_name="MCA Mini Operator",
            password=self.password,
            role=UserRole.MINI_CANTEEN_OPERATOR,
            assigned_canteen_location=self.mca_loc,
        )
        self.snh_operator = User.objects.create_user(
            username="snh_canteen_op",
            email="snh.op@kongu.edu",
            full_name="SNH Mini Operator",
            password=self.password,
            role=UserRole.MINI_CANTEEN_OPERATOR,
            assigned_canteen_location=self.snh_loc,
        )
        self.main_admin = User.objects.create_user(
            username="campus_admin",
            email="admin@kongu.edu",
            full_name="Main Campus Admin",
            password=self.password,
            role=UserRole.MAIN_ADMIN,
        )
        self.security_officer = User.objects.create_user(
            username="sec_officer",
            email="security@kongu.edu",
            full_name="Security Officer",
            password=self.password,
            role=UserRole.SECURITY_OFFICER,
        )
        self.superuser = User.objects.create_superuser(
            username="root_super",
            email="root@kongu.edu",
            password=self.password,
            role=UserRole.MAIN_ADMIN,
        )

        self.category = FoodCategory.objects.create(
            name="Meals",
            description="Lunch meals and rice varieties",
            display_order=1,
        )
        self.veg_meals = FoodItem.objects.create(
            category=self.category,
            name="Veg Meals",
            description="Full South Indian meals",
            price=Decimal("70.00"),
            is_enabled=True,
            is_available=True,
            created_by=self.canteen_operator,
        )
        self.dosa = FoodItem.objects.create(
            category=self.category,
            name="Masala Dosa",
            description="Crispy masala dosa",
            price=Decimal("50.00"),
            is_enabled=True,
            is_available=True,
            created_by=self.canteen_operator,
        )

        # Veg Meals available everywhere; Masala Dosa ONLY at Main Canteen
        for loc in (self.main_loc, self.mca_loc, self.snh_loc):
            MenuAvailability.objects.create(
                food_item=self.veg_meals,
                location=loc,
                is_available=True,
                updated_by=self.canteen_operator,
            )
            MenuAvailability.objects.create(
                food_item=self.dosa,
                location=loc,
                is_available=(loc == self.main_loc),
                updated_by=self.canteen_operator,
            )

    def _create_confirmed_order(self, location: CanteenLocation, qty: int = 2, item: FoodItem | None = None):
        target_item = item or self.veg_meals
        morning_ist = datetime(2026, 12, 14, 10, 30, 0, tzinfo=IST)
        with patch("django.utils.timezone.now", return_value=morning_ist):
            self.client.force_authenticate(user=self.student)
            order_resp = self.client.post(
                reverse("canteen-orders"),
                {
                    "location_code": location.code,
                    "use_cart": False,
                    "items": [{"food_item_id": target_item.id, "quantity": qty}],
                },
                format="json",
            )
            self.assertEqual(order_resp.status_code, status.HTTP_201_CREATED, order_resp.data)
            order_id = order_resp.data["id"]

            init_resp = self.client.post(
                reverse("canteen-payment-initiate"),
                {"order_id": order_id, "gateway_mode": "SIMULATED"},
                format="json",
            )
            self.assertEqual(init_resp.status_code, status.HTTP_201_CREATED)
            pay_ref = init_resp.data["payment"]["payment_reference"]

            verify_resp = self.client.post(
                reverse("canteen-payment-verify"),
                {"payment_reference": pay_ref, "outcome": "SUCCESS"},
                format="json",
            )
            self.assertEqual(verify_resp.status_code, status.HTTP_200_OK)
            return Order.objects.get(id=order_id), verify_resp.data["order"]["collection"]["pin"]

    # 1. Authorized canteen admin login (strictly via official college email ID)
    def test_01_authorized_canteen_admin_login(self):
        # Main Canteen Operator login by college email
        resp = self.client.post(
            reverse("auth-canteen-login"),
            {"email": "canteen@kongu.edu", "password": self.password},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["user"]["role"], UserRole.CANTEEN_OPERATOR)
        self.assertEqual(resp.data["user"]["portal_redirect"], "/canteen-admin/dashboard")

        # Mini-Canteen Operator login by college email
        self.client.post(reverse("auth-logout"))
        resp2 = self.client.post(
            reverse("auth-canteen-login"),
            {"email": "mca.op@kongu.edu", "password": self.password},
            format="json",
        )
        self.assertEqual(resp2.status_code, status.HTTP_200_OK)
        self.assertEqual(resp2.data["user"]["role"], UserRole.MINI_CANTEEN_OPERATOR)
        self.assertEqual(resp2.data["user"]["portal_redirect"], "/mini-canteen/dashboard")
        self.assertEqual(resp2.data["user"]["assigned_canteen_location"]["code"], "MCA")

        # Bare username or external email must be rejected
        self.client.post(reverse("auth-logout"))
        bare_resp = self.client.post(
            reverse("auth-canteen-login"),
            {"email": "mca_canteen_op", "password": self.password},
            format="json",
        )
        self.assertEqual(bare_resp.status_code, status.HTTP_400_BAD_REQUEST)

    # 2. Unauthorized user login/access
    def test_02_unauthorized_user_canteen_portal_access_denied(self):
        for unauthorized in (self.student, self.staff, self.main_admin, self.security_officer, self.superuser):
            resp = self.client.post(
                reverse("auth-canteen-login"),
                {"email": unauthorized.email, "password": self.password},
                format="json",
            )
            self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

        # Student cannot call canteen operator dashboard or category creation
        self.client.force_authenticate(user=self.student)
        self.assertEqual(
            self.client.get(reverse("canteen-dashboard-summary")).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(reverse("canteen-categories"), {"name": "Unauthorized"}, format="json").status_code,
            status.HTTP_403_FORBIDDEN,
        )

    # 3. Student ordering + price snapshot + cancellation disallowed
    def test_03_student_ordering_price_snapshot_and_no_cancel(self):
        self.client.force_authenticate(user=self.student)
        # Select location & add item to cart
        self.assertEqual(
            self.client.patch(
                reverse("canteen-cart-location"),
                {"location_code": "MAIN"},
                format="json",
            ).status_code,
            status.HTTP_200_OK,
        )
        cart_resp = self.client.post(
            reverse("canteen-cart-items"),
            {"food_item_id": self.veg_meals.id, "quantity": 2, "location_code": "MAIN"},
            format="json",
        )
        self.assertEqual(cart_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(cart_resp.data["subtotal_amount"], "140.00")

        order_resp = self.client.post(
            reverse("canteen-orders"),
            {"location_code": "MAIN", "use_cart": True, "idempotency_key": "ord-key-1"},
            format="json",
        )
        self.assertEqual(order_resp.status_code, status.HTTP_201_CREATED)
        order_id = order_resp.data["id"]
        self.assertEqual(order_resp.data["total_amount"], "140.00")
        self.assertEqual(order_resp.data["delivery_fee"], "0.00")

        # Duplicate idempotent order POST returns existing order
        dup_resp = self.client.post(
            reverse("canteen-orders"),
            {"location_code": "MAIN", "use_cart": True, "idempotency_key": "ord-key-1"},
            format="json",
        )
        self.assertEqual(dup_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(dup_resp.data["id"], order_id)

        # Menu price change later does NOT mutate historical OrderItem snapshot
        self.veg_meals.price = Decimal("95.00")
        self.veg_meals.save()
        fetched = self.client.get(reverse("canteen-order-detail", args=[order_id]))
        self.assertEqual(fetched.data["items"][0]["unit_price_snapshot"], "70.00")
        self.assertEqual(fetched.data["total_amount"], "140.00")

        # Customer cancellation is forbidden
        self.assertEqual(
            self.client.delete(reverse("canteen-order-detail", args=[order_id])).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(reverse("canteen-order-cancel-blocked", args=[order_id])).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    # 4. Menu availability
    def test_04_manual_menu_availability_controls(self):
        self.client.force_authenticate(user=self.canteen_operator)
        disable_resp = self.client.patch(
            reverse("canteen-menu-detail", args=[self.veg_meals.id]),
            {"is_available": False},
            format="json",
        )
        self.assertEqual(disable_resp.status_code, status.HTTP_200_OK)

        self.client.force_authenticate(user=self.student)
        menu_resp = self.client.get(reverse("canteen-menu"), {"location": "MAIN"})
        names = [item["name"] for item in menu_resp.data["results"]]
        self.assertNotIn("Veg Meals", names)

        order_resp = self.client.post(
            reverse("canteen-orders"),
            {
                "location_code": "MAIN",
                "use_cart": False,
                "items": [{"food_item_id": self.veg_meals.id, "quantity": 1}],
            },
            format="json",
        )
        self.assertEqual(order_resp.status_code, status.HTTP_400_BAD_REQUEST)

    # 5. Location-based menu restrictions
    def test_05_location_based_menu_restrictions(self):
        self.client.force_authenticate(user=self.student)
        # Masala Dosa is unavailable at MCA
        mca_menu = self.client.get(reverse("canteen-menu"), {"location": "MCA"})
        mca_names = [item["name"] for item in mca_menu.data["results"]]
        self.assertIn("Veg Meals", mca_names)
        self.assertNotIn("Masala Dosa", mca_names)

        # Attempting to order Masala Dosa at MCA fails
        bad_order = self.client.post(
            reverse("canteen-orders"),
            {
                "location_code": "MCA",
                "use_cart": False,
                "items": [{"food_item_id": self.dosa.id, "quantity": 1}],
            },
            format="json",
        )
        self.assertEqual(bad_order.status_code, status.HTTP_400_BAD_REQUEST)

        # MCA operator cannot alter SNH availability
        self.client.force_authenticate(user=self.mca_operator)
        cross_avail = self.client.patch(
            reverse("canteen-menu-availability", args=[self.dosa.id]),
            {"location_code": "SNH", "is_available": True},
            format="json",
        )
        self.assertEqual(cross_avail.status_code, status.HTTP_403_FORBIDDEN)

    # 6. 11:30 AM cutoff boundary (timezone-aware Asia/Kolkata)
    def test_06_1130_am_ist_cutoff_boundary(self):
        at_cutoff_ist = datetime(2026, 12, 14, 11, 30, 0, tzinfo=IST)
        self.client.force_authenticate(user=self.student)
        with patch("django.utils.timezone.now", return_value=at_cutoff_ist):
            mca_resp = self.client.post(
                reverse("canteen-orders"),
                {
                    "location_code": "MCA",
                    "use_cart": False,
                    "items": [{"food_item_id": self.veg_meals.id, "quantity": 1}],
                },
                format="json",
            )
            self.assertEqual(mca_resp.status_code, status.HTTP_201_CREATED)

            snh_resp = self.client.post(
                reverse("canteen-orders"),
                {
                    "location_code": "SNH",
                    "use_cart": False,
                    "items": [{"food_item_id": self.veg_meals.id, "quantity": 1}],
                },
                format="json",
            )
            self.assertEqual(snh_resp.status_code, status.HTTP_201_CREATED)

    # 7. Orders after cutoff (MCA & SNH rejected; Main Canteen unaffected)
    def test_07_orders_after_cutoff_rejected_for_mini_canteens_only(self):
        after_cutoff_ist = datetime(2026, 12, 14, 11, 30, 1, tzinfo=IST)
        self.client.force_authenticate(user=self.student)
        with patch("django.utils.timezone.now", return_value=after_cutoff_ist):
            for code in ("MCA", "SNH"):
                resp = self.client.post(
                    reverse("canteen-orders"),
                    {
                        "location_code": code,
                        "use_cart": False,
                        "items": [{"food_item_id": self.veg_meals.id, "quantity": 1}],
                    },
                    format="json",
                )
                self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

            # Main Canteen has no 11:30 AM cutoff
            main_resp = self.client.post(
                reverse("canteen-orders"),
                {
                    "location_code": "MAIN",
                    "use_cart": False,
                    "items": [{"food_item_id": self.veg_meals.id, "quantity": 1}],
                },
                format="json",
            )
            self.assertEqual(main_resp.status_code, status.HTTP_201_CREATED)

    # 8. Payment verification & 5-minute grace period
    def test_08_payment_verification_and_grace_period(self):
        t0 = datetime(2026, 12, 14, 10, 0, 0, tzinfo=IST)
        self.client.force_authenticate(user=self.student)
        with patch("django.utils.timezone.now", return_value=t0):
            order_resp = self.client.post(
                reverse("canteen-orders"),
                {
                    "location_code": "MAIN",
                    "use_cart": False,
                    "items": [{"food_item_id": self.veg_meals.id, "quantity": 1}],
                },
                format="json",
            )
            order_id = order_resp.data["id"]
            init_resp = self.client.post(
                reverse("canteen-payment-initiate"),
                {"order_id": order_id},
                format="json",
            )
            pay_ref = init_resp.data["payment"]["payment_reference"]
            self.assertTrue(init_resp.data["payment"]["is_simulated"])

        # After 5 minutes (5m 1s), verification fails & expires order
        t_expired = t0 + timedelta(minutes=5, seconds=1)
        with patch("django.utils.timezone.now", return_value=t_expired):
            exp_resp = self.client.post(
                reverse("canteen-payment-verify"),
                {"payment_reference": pay_ref, "outcome": "SUCCESS"},
                format="json",
            )
            self.assertEqual(exp_resp.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertEqual(Order.objects.get(id=order_id).status, Order.OrderStatus.EXPIRED_UNPAID)

    # 9. Duplicate payment callbacks (strictly idempotent)
    def test_09_duplicate_payment_callbacks_are_idempotent(self):
        t0 = datetime(2026, 12, 14, 10, 15, 0, tzinfo=IST)
        self.client.force_authenticate(user=self.student)
        with patch("django.utils.timezone.now", return_value=t0):
            order_resp = self.client.post(
                reverse("canteen-orders"),
                {
                    "location_code": "MAIN",
                    "use_cart": False,
                    "items": [{"food_item_id": self.veg_meals.id, "quantity": 1}],
                },
                format="json",
            )
            order_id = order_resp.data["id"]
            init_resp = self.client.post(
                reverse("canteen-payment-initiate"),
                {"order_id": order_id, "idempotency_key": "pay-idem-1"},
                format="json",
            )
            pay_ref = init_resp.data["payment"]["payment_reference"]

            first_cb = self.client.post(
                reverse("canteen-payment-verify"),
                {"payment_reference": pay_ref, "outcome": "SUCCESS"},
                format="json",
            )
            self.assertEqual(first_cb.status_code, status.HTTP_200_OK)
            self.assertFalse(first_cb.data["already_verified"])
            pin_1 = first_cb.data["order"]["collection"]["pin"]

            # Duplicate callback
            second_cb = self.client.post(
                reverse("canteen-payment-verify"),
                {"payment_reference": pay_ref, "outcome": "SUCCESS"},
                format="json",
            )
            self.assertEqual(second_cb.status_code, status.HTTP_200_OK)
            self.assertTrue(second_cb.data["already_verified"])
            self.assertEqual(second_cb.data["order"]["collection"]["pin"], pin_1)
            self.assertEqual(Payment.objects.filter(order_id=order_id, status="SUCCESS").count(), 1)
            self.assertEqual(Collection.objects.filter(order_id=order_id).count(), 1)

    # 10. Dispatch batch assignment + exclusivity + mini-canteen receiving
    def test_10_dispatch_batch_assignment_and_receiving(self):
        order_mca, _ = self._create_confirmed_order(self.mca_loc, qty=1)

        self.client.force_authenticate(user=self.canteen_operator)
        batch_resp = self.client.post(
            reverse("canteen-dispatch"),
            {"target_location_code": "MCA", "order_ids": [order_mca.id]},
            format="json",
        )
        self.assertEqual(batch_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(batch_resp.data["delivery_fee"], "0.00")
        batch_id = batch_resp.data["id"]

        # Prevent assigning the same order to a second active batch
        dup_batch_resp = self.client.post(
            reverse("canteen-dispatch"),
            {"target_location_code": "MCA", "order_ids": [order_mca.id]},
            format="json",
        )
        self.assertEqual(dup_batch_resp.status_code, status.HTTP_400_BAD_REQUEST)

        # Dispatch batch
        self.assertEqual(
            self.client.post(reverse("canteen-dispatch-send", args=[batch_id])).status_code,
            status.HTTP_200_OK,
        )

        # SNH operator cannot receive MCA batch
        self.client.force_authenticate(user=self.snh_operator)
        self.assertEqual(
            self.client.post(reverse("canteen-dispatch-receive", args=[batch_id])).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # MCA operator receives batch -> order becomes READY_FOR_COLLECTION
        self.client.force_authenticate(user=self.mca_operator)
        recv_resp = self.client.post(reverse("canteen-dispatch-receive", args=[batch_id]))
        self.assertEqual(recv_resp.status_code, status.HTTP_200_OK)
        order_mca.refresh_from_db()
        self.assertEqual(order_mca.status, Order.OrderStatus.READY_FOR_COLLECTION)

    # 11. Collection PIN verification
    def test_11_collection_pin_verification(self):
        order_main, pin = self._create_confirmed_order(self.main_loc, qty=1)

        self.client.force_authenticate(user=self.canteen_operator)
        # Move to READY_FOR_COLLECTION
        self.assertEqual(
            self.client.patch(
                reverse("canteen-order-status", args=[order_main.id]),
                {"status": Order.OrderStatus.READY_FOR_COLLECTION},
                format="json",
            ).status_code,
            status.HTTP_200_OK,
        )

        # Wrong PIN fails
        bad_verify = self.client.post(
            reverse("canteen-collection-verify"),
            {"order_id": order_main.id, "pin": "000000" if pin != "000000" else "999999"},
            format="json",
        )
        self.assertEqual(bad_verify.status_code, status.HTTP_400_BAD_REQUEST)

        # Valid PIN succeeds, records operator/timestamp, wipes encrypted PIN
        good_verify = self.client.post(
            reverse("canteen-collection-verify"),
            {"order_id": order_main.id, "pin": pin},
            format="json",
        )
        self.assertEqual(good_verify.status_code, status.HTTP_200_OK)
        collection = Collection.objects.get(order=order_main)
        self.assertTrue(collection.is_collected)
        self.assertEqual(collection.verified_by_id, self.canteen_operator.id)
        self.assertIsNotNone(collection.collected_at)
        self.assertEqual(collection.pin_encrypted, "")
        self.assertEqual(Order.objects.get(id=order_main.id).status, Order.OrderStatus.COMPLETED)

    # 12. Duplicate collection prevention
    def test_12_duplicate_collection_pin_prevention(self):
        order_main, pin = self._create_confirmed_order(self.main_loc, qty=1)
        self.client.force_authenticate(user=self.canteen_operator)
        self.client.patch(
            reverse("canteen-order-status", args=[order_main.id]),
            {"status": Order.OrderStatus.READY_FOR_COLLECTION},
            format="json",
        )
        first = self.client.post(
            reverse("canteen-collection-verify"),
            {"order_id": order_main.id, "pin": pin},
            format="json",
        )
        self.assertEqual(first.status_code, status.HTTP_200_OK)

        second = self.client.post(
            reverse("canteen-collection-verify"),
            {"order_id": order_main.id, "pin": pin},
            format="json",
        )
        self.assertEqual(second.status_code, status.HTTP_409_CONFLICT)

    # 13. Partial fulfilment approval (approve, reject, and 5-min timeout)
    def test_13_partial_fulfilment_approval_and_timeout(self):
        # Case A: Student approves within 5 minutes -> partial refund
        order_a, _ = self._create_confirmed_order(self.main_loc, qty=2)
        item_a = order_a.items.first()
        t0 = datetime(2026, 12, 14, 10, 40, 0, tzinfo=IST)

        self.client.force_authenticate(user=self.canteen_operator)
        with patch("django.utils.timezone.now", return_value=t0):
            req_resp = self.client.post(
                reverse("canteen-fulfilment-request"),
                {
                    "order_id": order_a.id,
                    "reason": "Only 1 meal portion remaining",
                    "items": [{"order_item_id": item_a.id, "fulfilled_quantity": 1}],
                },
                format="json",
            )
            self.assertEqual(req_resp.status_code, status.HTTP_201_CREATED)
            req_id = req_resp.data["id"]
            self.assertEqual(req_resp.data["refund_amount"], "70.00")

        self.client.force_authenticate(user=self.student)
        with patch("django.utils.timezone.now", return_value=t0 + timedelta(minutes=2)):
            approve_resp = self.client.post(
                reverse("canteen-fulfilment-respond", args=[req_id]),
                {"decision": "APPROVE"},
                format="json",
            )
            self.assertEqual(approve_resp.status_code, status.HTTP_200_OK)
            order_a.refresh_from_db()
            self.assertEqual(order_a.total_amount, Decimal("70.00"))
            self.assertEqual(order_a.refunded_amount, Decimal("70.00"))
            self.assertEqual(order_a.status, Order.OrderStatus.PREPARING)

        # Case B: No response after 5 minutes -> cancellation + full refund
        order_b, _ = self._create_confirmed_order(self.main_loc, qty=2)
        item_b = order_b.items.first()
        self.client.force_authenticate(user=self.canteen_operator)
        with patch("django.utils.timezone.now", return_value=t0):
            req_b = self.client.post(
                reverse("canteen-fulfilment-request"),
                {
                    "order_id": order_b.id,
                    "items": [{"order_item_id": item_b.id, "fulfilled_quantity": 1}],
                },
                format="json",
            )
            req_b_id = req_b.data["id"]

        self.client.force_authenticate(user=self.student)
        with patch("django.utils.timezone.now", return_value=t0 + timedelta(minutes=5, seconds=5)):
            late_resp = self.client.post(
                reverse("canteen-fulfilment-respond", args=[req_b_id]),
                {"decision": "APPROVE"},
                format="json",
            )
            self.assertEqual(late_resp.status_code, status.HTTP_400_BAD_REQUEST)
            order_b.refresh_from_db()
            self.assertEqual(order_b.status, Order.OrderStatus.CANCELLED)
            self.assertEqual(order_b.refunded_amount, Decimal("140.00"))
            self.assertEqual(
                FulfilmentRequest.objects.get(id=req_b_id).status,
                FulfilmentRequest.FulfilmentStatus.TIMED_OUT_CANCELLED,
            )

    # 14. Refund calculations & uncollected order non-refundable rule
    def test_14_refund_calculations_and_uncollected_order_rule(self):
        order_ready, _ = self._create_confirmed_order(self.main_loc, qty=2)
        self.client.force_authenticate(user=self.canteen_operator)
        self.client.patch(
            reverse("canteen-order-status", args=[order_ready.id]),
            {"status": Order.OrderStatus.READY_FOR_COLLECTION},
            format="json",
        )

        # Uncollected READY_FOR_COLLECTION order cannot be refunded
        uncollected_ref = self.client.post(
            reverse("canteen-refunds"),
            {
                "order_id": order_ready.id,
                "amount": "140.00",
                "refund_type": Refund.RefundType.FULL,
                "reason": Refund.RefundReason.OPERATOR_CANCELLED_UNFULFILLABLE,
            },
            format="json",
        )
        self.assertEqual(uncollected_ref.status_code, status.HTTP_400_BAD_REQUEST)

        # Mini-canteen operator cannot initiate refunds directly
        order_conf, _ = self._create_confirmed_order(self.mca_loc, qty=2)
        self.client.force_authenticate(user=self.mca_operator)
        mini_ref = self.client.post(
            reverse("canteen-refunds"),
            {
                "order_id": order_conf.id,
                "amount": "50.00",
                "refund_type": Refund.RefundType.PARTIAL,
                "reason": Refund.RefundReason.PARTIAL_FULFILMENT_ADJUSTMENT,
            },
            format="json",
        )
        self.assertEqual(mini_ref.status_code, status.HTTP_403_FORBIDDEN)

        # Main canteen operator cannot over-refund past payment amount
        self.client.force_authenticate(user=self.canteen_operator)
        over_ref = self.client.post(
            reverse("canteen-refunds"),
            {
                "order_id": order_conf.id,
                "amount": "200.00",
                "refund_type": Refund.RefundType.FULL,
                "reason": Refund.RefundReason.OPERATOR_CANCELLED_UNFULFILLABLE,
            },
            format="json",
        )
        self.assertEqual(over_ref.status_code, status.HTTP_400_BAD_REQUEST)

        # Valid full refund on CONFIRMED order succeeds
        valid_ref = self.client.post(
            reverse("canteen-refunds"),
            {
                "order_id": order_conf.id,
                "amount": "140.00",
                "refund_type": Refund.RefundType.FULL,
                "reason": Refund.RefundReason.OPERATOR_CANCELLED_UNFULFILLABLE,
            },
            format="json",
        )
        self.assertEqual(valid_ref.status_code, status.HTTP_201_CREATED)
        order_conf.refresh_from_db()
        self.assertEqual(order_conf.refunded_amount, Decimal("140.00"))
        self.assertEqual(order_conf.status, Order.OrderStatus.CANCELLED)

    # 15. Cross-module access restrictions
    def test_15_cross_module_access_restrictions(self):
        restricted_urls = [
            reverse("module-administration"),
            reverse("module-lost-and-found"),
            reverse("module-incidents"),
            reverse("module-navigation"),
            reverse("module-feedback"),
        ]
        for operator in (self.canteen_operator, self.mca_operator, self.snh_operator):
            self.client.force_authenticate(user=operator)
            for url in restricted_urls:
                resp = self.client.get(url)
                self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN, f"{operator.username} accessed {url}")

            # Also cannot access Django admin
            self.client.force_login(operator)
            admin_resp = self.client.get("/admin/")
            self.assertIn(admin_resp.status_code, (status.HTTP_302_FOUND, status.HTTP_403_FORBIDDEN))
            if admin_resp.status_code == status.HTTP_302_FOUND:
                self.assertIn("/admin/login", admin_resp.url)
            self.client.logout()

    # 16. Official college email ID enforcement on login and signup
    def test_16_college_email_enforcement_on_login_and_signup(self):
        # Personal email rejected on signup
        bad_signup = self.client.post(
            reverse("auth-signup"),
            {
                "email": "personal.user@gmail.com",
                "full_name": "External User",
                "password": self.password,
                "role": UserRole.STUDENT,
            },
            format="json",
        )
        self.assertEqual(bad_signup.status_code, status.HTTP_400_BAD_REQUEST)

        # Role escalation (including STAFF bypass) rejected on public student signup
        for forbidden_role in (UserRole.CANTEEN_OPERATOR, UserRole.STAFF, UserRole.MAIN_ADMIN):
            esc_signup = self.client.post(
                reverse("auth-signup"),
                {
                    "email": f"attacker.{forbidden_role.lower()}@kongu.edu",
                    "full_name": "Attacker",
                    "password": self.password,
                    "role": forbidden_role,
                },
                format="json",
            )
            self.assertEqual(esc_signup.status_code, status.HTTP_400_BAD_REQUEST)

        # Valid college email signup succeeds
        good_signup = self.client.post(
            reverse("auth-signup"),
            {
                "email": "new.student@kongu.ac.in",
                "full_name": "Divya Bharathi",
                "password": self.password,
                "role": UserRole.STUDENT,
            },
            format="json",
        )
        self.assertEqual(good_signup.status_code, status.HTTP_201_CREATED)
        self.assertEqual(good_signup.data["user"]["role"], UserRole.STUDENT)
        self.assertEqual(good_signup.data["user"]["email"], "new.student@kongu.ac.in")

        # Bare username & non-college email rejected on campus login
        self.client.post(reverse("auth-logout"))
        self.assertEqual(
            self.client.post(
                reverse("auth-login"),
                {"email": "student_ece", "password": self.password},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.post(
                reverse("auth-login"),
                {"email": "student_ece@gmail.com", "password": self.password},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Official college email login succeeds
        ok_login = self.client.post(
            reverse("auth-login"),
            {"email": "new.student@kongu.ac.in", "password": self.password},
            format="json",
        )
        self.assertEqual(ok_login.status_code, status.HTTP_200_OK)

    # 17. Confirmed order creates notification for Canteen Admin & scoped Mini-Canteen Operator
    def test_17_order_confirmed_notification_to_canteen_admin(self):
        # Unpaid order must NOT trigger a confirmed-order notification yet
        self.client.force_authenticate(user=self.student)
        morning_ist = datetime(2026, 12, 14, 10, 30, 0, tzinfo=IST)
        with patch("django.utils.timezone.now", return_value=morning_ist):
            ord_resp = self.client.post(
                reverse("canteen-orders"),
                {
                    "location_code": "MCA",
                    "use_cart": False,
                    "items": [{"food_item_id": self.veg_meals.id, "quantity": 1}],
                },
                format="json",
            )
            order_id = ord_resp.data["id"]
            self.assertEqual(CanteenNotification.objects.filter(order_id=order_id).count(), 0)

            pay_init = self.client.post(
                reverse("canteen-payment-initiate"),
                {"order_id": order_id},
                format="json",
            )
            pay_ref = pay_init.data["payment"]["payment_reference"]
            verify_resp = self.client.post(
                reverse("canteen-payment-verify"),
                {"payment_reference": pay_ref, "outcome": "SUCCESS"},
                format="json",
            )
            self.assertEqual(verify_resp.status_code, status.HTTP_200_OK)

        # Student cannot read operator notifications
        self.assertEqual(
            self.client.get(reverse("canteen-notifications")).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Main Canteen Operator sees the confirmed order notification
        self.client.force_authenticate(user=self.canteen_operator)
        main_notif = self.client.get(reverse("canteen-notifications"))
        self.assertEqual(main_notif.status_code, status.HTTP_200_OK)
        self.assertEqual(main_notif.data["unread_count"], 1)
        notif_id = main_notif.data["notifications"][0]["id"]
        self.assertIn("Veg Meals x 1", main_notif.data["notifications"][0]["message"])

        # MCA Mini-Canteen Operator sees it; SNH Mini-Canteen Operator does NOT
        self.client.force_authenticate(user=self.mca_operator)
        self.assertEqual(self.client.get(reverse("canteen-notifications")).data["unread_count"], 1)

        self.client.force_authenticate(user=self.snh_operator)
        self.assertEqual(self.client.get(reverse("canteen-notifications")).data["unread_count"], 0)

        # Mark read by Main Canteen Operator
        self.client.force_authenticate(user=self.canteen_operator)
        read_resp = self.client.post(reverse("canteen-notification-read", args=[notif_id]))
        self.assertEqual(read_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(read_resp.data["is_read"])
        self.assertEqual(self.client.get(reverse("canteen-notifications")).data["unread_count"], 0)

    # 18. Cart add/update validation, location switching pruning, and cutoff guard
    def test_18_cart_location_switch_pruning_and_validation(self):
        morning_ist = datetime(2026, 12, 14, 10, 30, 0, tzinfo=IST)
        self.client.force_authenticate(user=self.student)

        with patch("django.utils.timezone.now", return_value=morning_ist):
            # Add MAIN-only item (Masala Dosa) and shared item (Veg Meals)
            self.assertEqual(
                self.client.post(
                    reverse("canteen-cart-items"),
                    {"food_item_id": self.dosa.id, "quantity": 1, "location_code": "MAIN"},
                    format="json",
                ).status_code,
                status.HTTP_201_CREATED,
            )
            self.assertEqual(
                self.client.post(
                    reverse("canteen-cart-items"),
                    {"food_item_id": self.veg_meals.id, "quantity": 1, "location_code": "MAIN"},
                    format="json",
                ).status_code,
                status.HTTP_201_CREATED,
            )

            # Switch location to MCA -> Masala Dosa is automatically pruned
            switch_resp = self.client.patch(
                reverse("canteen-cart-location"),
                {"location_code": "MCA"},
                format="json",
            )
            self.assertEqual(switch_resp.status_code, status.HTTP_200_OK)
            self.assertEqual(switch_resp.data["removed_unavailable_items"], ["Masala Dosa"])
            self.assertEqual(len(switch_resp.data["items"]), 1)
            self.assertEqual(switch_resp.data["items"][0]["food_item"], self.veg_meals.id)

            # Malformed cart payloads return clean 400 validation errors
            bad_add = self.client.post(
                reverse("canteen-cart-items"),
                {"food_item_id": "invalid", "quantity": "abc"},
                format="json",
            )
            self.assertEqual(bad_add.status_code, status.HTTP_400_BAD_REQUEST)

        # Adding to MCA cart after 11:30 AM IST cutoff is blocked
        after_cutoff = datetime(2026, 12, 14, 11, 35, 0, tzinfo=IST)
        with patch("django.utils.timezone.now", return_value=after_cutoff):
            late_add = self.client.post(
                reverse("canteen-cart-items"),
                {"food_item_id": self.veg_meals.id, "quantity": 1, "location_code": "MCA"},
                format="json",
            )
            self.assertEqual(late_add.status_code, status.HTTP_400_BAD_REQUEST)

