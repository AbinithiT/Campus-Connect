"""Automated tests for centralized RBAC, Staff Registration, Multi-Role Access, and 3-Module Isolation."""

from datetime import date, timedelta
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import AccountCategory, AccountStatus, UserRole
from canteen.models import CanteenLocation
from lost_found.models import LostFoundItem
from rbac.models import AuditLog, Module, Role, StaffAccessRequest, UserRoleAssignment

User = get_user_model()


class RbacAndModulesTestSuite(APITestCase):
    def setUp(self):
        self.password = "KecRbac#2026"
        self.main_loc = CanteenLocation.objects.get(code=CanteenLocation.LocationCode.MAIN)
        self.mca_loc = CanteenLocation.objects.get(code=CanteenLocation.LocationCode.MCA)
        self.snh_loc = CanteenLocation.objects.get(code=CanteenLocation.LocationCode.SNH)

        self.main_admin = User.objects.create_user(
            username="kec_main_admin",
            email="main.admin@kongu.edu",
            full_name="Main Administrator",
            password=self.password,
            role=UserRole.MAIN_ADMIN,
            account_category=AccountCategory.ADMINISTRATOR,
            account_status=AccountStatus.ACTIVE,
        )
        self.student = User.objects.create_user(
            username="kec_student",
            email="student.one@kongu.edu",
            full_name="Student One",
            password=self.password,
            role=UserRole.STUDENT,
            account_category=AccountCategory.STUDENT,
            account_status=AccountStatus.ACTIVE,
        )
        self.general_staff = User.objects.create_user(
            username="kec_general_staff",
            email="general.staff@kongu.edu",
            full_name="General Staff",
            staff_id="KEC-GS-001",
            department="CSE",
            designation="Lecturer",
            password=self.password,
            role=UserRole.STAFF,
            account_category=AccountCategory.STAFF,
            account_status=AccountStatus.ACTIVE,
        )

    def test_01_seeded_three_modules_and_roles_exist(self):
        self.assertEqual(set(Module.objects.values_list("code", flat=True)), {"LOST_FOUND", "CANTEEN", "ROUTES"})
        expected_roles = {
            "STUDENT",
            "GENERAL_STAFF",
            "MAIN_ADMIN",
            "LOST_FOUND_OFFICER",
            "CANTEEN_OPERATOR",
            "MINI_CANTEEN_OPERATOR",
            "ROUTE_MANAGER",
        }
        self.assertTrue(expected_roles.issubset(set(Role.objects.values_list("code", flat=True))))

    def test_02_staff_self_registration_pending_approval_and_no_self_approval(self):
        reg_resp = self.client.post(
            reverse("auth-staff-register"),
            {
                "full_name": "Prof. Kavitha",
                "email": "kavitha.mca@kongu.edu",
                "staff_id": "KEC-MCA-202",
                "department": "MCA",
                "designation": "Assistant Professor",
                "contact_number": "9876543210",
                "requested_role_code": "LOST_FOUND_OFFICER",
                "request_reason": "Department Lost & Found coordinator",
                "password": self.password,
                "confirm_password": self.password,
            },
            format="json",
        )
        self.assertEqual(reg_resp.status_code, status.HTTP_201_CREATED)
        staff_user = User.objects.get(email="kavitha.mca@kongu.edu")
        self.assertEqual(staff_user.account_status, AccountStatus.PENDING)

        # Pending staff cannot log in
        login_resp = self.client.post(
            reverse("auth-login"),
            {"email": "kavitha.mca@kongu.edu", "password": self.password},
            format="json",
        )
        self.assertEqual(login_resp.status_code, status.HTTP_403_FORBIDDEN)

        # Pending/non-admin staff cannot approve their own request
        req_obj = StaffAccessRequest.objects.get(user=staff_user)
        self.client.force_authenticate(user=staff_user)
        self.assertEqual(
            self.client.post(
                reverse("rbac-staff-request-review", args=[req_obj.id]),
                {"decision": "APPROVE"},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Main Admin approves registration without automatically granting operational roles
        self.client.force_authenticate(user=self.main_admin)
        approve_resp = self.client.post(
            reverse("rbac-staff-request-review", args=[req_obj.id]),
            {"decision": "APPROVE", "assign_requested_role": False},
            format="json",
        )
        self.assertEqual(approve_resp.status_code, status.HTTP_200_OK)
        staff_user.refresh_from_db()
        self.assertEqual(staff_user.account_status, AccountStatus.ACTIVE)
        self.assertFalse(staff_user.has_role("LOST_FOUND_OFFICER"))

        # Approved staff can now log in, but still cannot moderate Lost & Found until role is assigned
        self.client.force_authenticate(user=None)
        ok_login = self.client.post(
            reverse("auth-login"),
            {"email": "kavitha.mca@kongu.edu", "password": self.password},
            format="json",
        )
        self.assertEqual(ok_login.status_code, status.HTTP_200_OK)
        lf_item = LostFoundItem.objects.create(
            reporter=self.student,
            item_type=LostFoundItem.ItemType.LOST,
            title="Calculator",
            description="Casio fx-991EX",
            location_detail="MBA Block",
            reported_date=date.today(),
        )
        self.assertEqual(
            self.client.patch(
                reverse("lost-found-moderate", args=[lf_item.id]),
                {"status": "RESOLVED"},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_03_admin_created_staff_token_activation_and_multi_role_access(self):
        self.client.force_authenticate(user=self.main_admin)
        create_resp = self.client.post(
            reverse("rbac-users"),
            {
                "full_name": "Staff A MultiRole",
                "email": "staff.a@kongu.edu",
                "staff_id": "KEC-STF-A1",
                "department": "Transport & Discipline",
                "designation": "Officer",
                "role_codes": ["LOST_FOUND_OFFICER", "ROUTE_MANAGER"],
            },
            format="json",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED, create_resp.data)
        token = create_resp.data["activation_token"]
        self.assertTrue(bool(token))
        staff_a = User.objects.get(email="staff.a@kongu.edu")
        self.assertEqual(staff_a.account_status, AccountStatus.PENDING)

        # Activate via one-time token (no plaintext password in logs)
        self.client.force_authenticate(user=None)
        act_resp = self.client.post(
            reverse("auth-activate"),
            {"token": token, "password": self.password, "confirm_password": self.password},
            format="json",
        )
        self.assertEqual(act_resp.status_code, status.HTTP_200_OK)
        staff_a.refresh_from_db()
        self.assertEqual(staff_a.account_status, AccountStatus.ACTIVE)

        # Staff A logs in -> /workspace with LOST_FOUND_OFFICER + ROUTE_MANAGER
        login_resp = self.client.post(
            reverse("auth-login"),
            {"email": "staff.a@kongu.edu", "password": self.password},
            format="json",
        )
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(login_resp.data["user"]["portal_redirect"], "/workspace")
        self.assertEqual(
            set(login_resp.data["user"]["active_roles"]),
            {"GENERAL_STAFF", "LOST_FOUND_OFFICER", "ROUTE_MANAGER"},
        )

        # Staff A can moderate Lost & Found and create Routes, but CANNOT access Canteen Admin or RBAC Admin
        lf_item = LostFoundItem.objects.create(
            reporter=self.student,
            item_type=LostFoundItem.ItemType.FOUND,
            title="Laptop Charger",
            description="Dell USB-C",
            location_detail="Library",
            reported_date=date.today(),
        )
        self.assertEqual(
            self.client.patch(
                reverse("lost-found-moderate", args=[lf_item.id]),
                {"status": "RESOLVED"},
                format="json",
            ).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.post(
                reverse("routes-list"),
                {
                    "route_code": "KEC-R09",
                    "route_name": "Tirupur – KEC",
                    "origin": "Tirupur",
                    "destination": "KEC Main Gate",
                    "stops": ["Tirupur", "Avinashi", "KEC"],
                    "departure_time": "07:15:00",
                    "arrival_time": "08:30:00",
                },
                format="json",
            ).status_code,
            status.HTTP_201_CREATED,
        )
        self.assertEqual(
            self.client.get(reverse("canteen-dashboard-summary")).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(reverse("rbac-users")).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_04_role_expiry_immediate_revocation_and_suspension(self):
        self.client.force_authenticate(user=self.main_admin)
        # Assign ROUTE_MANAGER with immediate expiry in past -> denied
        past_expiry = (timezone.now() - timedelta(minutes=5)).isoformat()
        self.client.post(
            reverse("rbac-user-roles", args=[self.general_staff.id]),
            {"role_codes": ["ROUTE_MANAGER"], "expires_at": past_expiry},
            format="json",
        )
        self.assertFalse(self.general_staff.has_role("ROUTE_MANAGER"))

        # Revoke past assignment and assign active ROUTE_MANAGER
        self.client.post(
            reverse("rbac-user-role-revoke", args=[self.general_staff.id]),
            {"role_code": "ROUTE_MANAGER"},
            format="json",
        )
        self.client.post(
            reverse("rbac-user-roles", args=[self.general_staff.id]),
            {"role_codes": ["ROUTE_MANAGER"]},
            format="json",
        )
        self.assertTrue(self.general_staff.has_role("ROUTE_MANAGER"))

        # Immediate revocation removes route management access right away
        self.client.post(
            reverse("rbac-user-role-revoke", args=[self.general_staff.id]),
            {"role_code": "ROUTE_MANAGER"},
            format="json",
        )
        self.client.force_authenticate(user=self.general_staff)
        self.assertEqual(
            self.client.post(
                reverse("routes-list"),
                {
                    "route_code": "KEC-R99",
                    "route_name": "Blocked Route",
                    "origin": "A",
                    "destination": "B",
                    "departure_time": "08:00:00",
                    "arrival_time": "09:00:00",
                },
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Suspend & reactivate account
        self.client.force_authenticate(user=self.main_admin)
        self.assertEqual(
            self.client.patch(
                reverse("rbac-user-status", args=[self.general_staff.id]),
                {"account_status": AccountStatus.SUSPENDED},
                format="json",
            ).status_code,
            status.HTTP_200_OK,
        )
        self.client.force_authenticate(user=None)
        self.assertEqual(
            self.client.post(
                reverse("auth-login"),
                {"email": self.general_staff.email, "password": self.password},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Audit logs recorded and accessible only by Main Admin
        self.client.force_authenticate(user=self.student)
        self.assertEqual(self.client.get(reverse("rbac-audit-logs")).status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.main_admin)
        audit_resp = self.client.get(reverse("rbac-audit-logs"))
        self.assertEqual(audit_resp.status_code, status.HTTP_200_OK)
        self.assertGreater(AuditLog.objects.count(), 0)

    def test_05_lost_found_image_and_campus_classroom_navigation(self):
        # Generate small in-memory PNG for Lost & Found attachment
        img_io = BytesIO()
        Image.new("RGB", (32, 32), color=(79, 70, 229)).save(img_io, format="PNG")
        img_io.seek(0)
        photo = SimpleUploadedFile("lost_id.png", img_io.read(), content_type="image/png")

        self.client.force_authenticate(user=self.student)
        lf_resp = self.client.post(
            reverse("lost-found-items"),
            {
                "item_type": "FOUND",
                "title": "Found Blue ID Card",
                "location_detail": "IT Park 2nd Floor",
                "reported_date": str(date.today()),
                "description": "Found near Classroom 204",
                "image": photo,
            },
            format="multipart",
        )
        self.assertEqual(lf_resp.status_code, status.HTTP_201_CREATED, lf_resp.data)
        self.assertTrue(bool(lf_resp.data["image"]))

        # Search classroom 204 & get indoor walking directions
        search_resp = self.client.get(reverse("routes-places"), {"search": "204"})
        self.assertEqual(search_resp.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(search_resp.data), 1)
        room_204_id = search_resp.data[0]["id"]

        nav_resp = self.client.get(reverse("routes-navigate"), {"to": room_204_id})
        self.assertEqual(nav_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(nav_resp.data["destination"]["room_number"], "204")
        self.assertGreaterEqual(len(nav_resp.data["steps"]), 2)
        self.assertGreaterEqual(len(nav_resp.data["polyline_points"]), 3)
        self.assertGreater(nav_resp.data["distance_meters"], 0)
        self.assertGreaterEqual(nav_resp.data["estimated_minutes"], 1)

        # Verify MBA & MCA are co-located in the MBA / MCA Block
        pg_places = self.client.get(reverse("routes-places"), {"search": "MBA / MCA"})
        self.assertEqual(pg_places.status_code, status.HTTP_200_OK)
        pg_codes = {p["place_code"] for p in pg_places.data}
        self.assertTrue({"MBA-BLK", "MCA-101", "MCA-LAB1", "MCA-CANTEEN"}.issubset(pg_codes))

        # Student cannot add new campus map places (ROUTE_MANAGER required)
        self.assertEqual(
            self.client.post(
                reverse("routes-places"),
                {
                    "place_code": "NEW-101",
                    "name": "Unauthorized Room",
                    "place_type": "CLASSROOM",
                    "block_name": "Test Block",
                },
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_06_simplified_staff_registration_and_admin_portal_login(self):
        # Multiple staff can self-register without staff_id, designation, or staff type
        for idx in (1, 2):
            resp = self.client.post(
                reverse("auth-staff-register"),
                {
                    "full_name": f"Staff Member {idx}",
                    "email": f"staff.simple{idx}@kongu.edu",
                    "department": "CSE",
                    "contact_number": f"987654320{idx}",
                    "password": self.password,
                    "confirm_password": self.password,
                },
                format="json",
            )
            self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
            user_obj = User.objects.get(email=f"staff.simple{idx}@kongu.edu")
            self.assertIsNone(user_obj.staff_id)
            self.assertEqual(user_obj.account_status, AccountStatus.PENDING)

        # Student / non-admin cannot use Admin Portal Login
        denied = self.client.post(
            reverse("auth-admin-login"),
            {"email": self.student.email, "password": self.password},
            format="json",
        )
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

        # Main Administrator logs into Admin Portal Login successfully
        allowed = self.client.post(
            reverse("auth-admin-login"),
            {"email": self.main_admin.email, "password": self.password},
            format="json",
        )
        self.assertEqual(allowed.status_code, status.HTTP_200_OK)
        self.assertIn("MAIN_ADMIN", allowed.data["user"]["active_roles"])

    def test_07_separate_student_and_staff_login_endpoints(self):
        # Student succeeds on student-login, rejected on staff-login
        self.assertEqual(
            self.client.post(
                reverse("auth-student-login"),
                {"email": self.student.email, "password": self.password},
                format="json",
            ).status_code,
            status.HTTP_200_OK,
        )
        self.client.logout()
        self.assertEqual(
            self.client.post(
                reverse("auth-staff-login"),
                {"email": self.student.email, "password": self.password},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Active staff succeeds on staff-login, rejected on student-login
        self.assertEqual(
            self.client.post(
                reverse("auth-staff-login"),
                {"email": self.general_staff.email, "password": self.password},
                format="json",
            ).status_code,
            status.HTTP_200_OK,
        )
        self.client.logout()
        self.assertEqual(
            self.client.post(
                reverse("auth-student-login"),
                {"email": self.general_staff.email, "password": self.password},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
