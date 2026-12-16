"""Management command to seed demo CampusConnect users and initial menu categories for local dev."""

import os

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import AccountCategory, AccountStatus, User, UserRole
from canteen.models import CanteenLocation, FoodCategory, FoodItem, MenuAvailability
from lost_found.models import LostFoundItem
from rbac.models import UserLocationAssignment
from rbac.services import assign_role_to_user, sync_user_legacy_role_field
from routes.models import CampusRoute


class Command(BaseCommand):
    help = "Seed CampusConnect roles and sample canteen menu items for local demonstration."

    def add_arguments(self, parser):
        parser.add_argument(
            "--password",
            type=str,
            default=os.environ.get("CAMPUSCONNECT_DEMO_PASSWORD", ""),
            help="Password for seeded demo accounts (or set CAMPUSCONNECT_DEMO_PASSWORD).",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        password = options["password"]
        if not password:
            raise CommandError(
                "Provide --password <value> or set CAMPUSCONNECT_DEMO_PASSWORD in environment."
            )

        main_loc = CanteenLocation.objects.get(code=CanteenLocation.LocationCode.MAIN)
        mca_loc = CanteenLocation.objects.get(code=CanteenLocation.LocationCode.MCA)
        snh_loc = CanteenLocation.objects.get(code=CanteenLocation.LocationCode.SNH)

        users_spec = [
            ("student1", "student1@kongu.edu", "Arun Kumar (Student)", UserRole.STUDENT, AccountCategory.STUDENT, None, []),
            ("staff1", "staff1@kongu.edu", "Dr. Priya S (Staff)", UserRole.STAFF, AccountCategory.STAFF, None, []),
            ("canteen_admin", "canteen.admin@kongu.edu", "Main Canteen Operator", UserRole.CANTEEN_OPERATOR, AccountCategory.STAFF, main_loc, ["CANTEEN_OPERATOR"]),
            ("mca_operator", "mca.canteen@kongu.edu", "MCA Mini-Canteen Operator", UserRole.MINI_CANTEEN_OPERATOR, AccountCategory.STAFF, mca_loc, ["MINI_CANTEEN_OPERATOR"]),
            ("snh_operator", "snh.canteen@kongu.edu", "SNH Mini-Canteen Operator", UserRole.MINI_CANTEEN_OPERATOR, AccountCategory.STAFF, snh_loc, ["MINI_CANTEEN_OPERATOR"]),
            ("main_admin", "admin@kongu.edu", "KEC Main Administrator", UserRole.MAIN_ADMIN, AccountCategory.ADMINISTRATOR, None, ["MAIN_ADMIN"]),
            ("lf_route_staff", "staff.ops@kongu.edu", "Multi-Role Operations Staff", UserRole.STAFF, AccountCategory.STAFF, None, ["LOST_FOUND_OFFICER", "ROUTE_MANAGER"]),
        ]

        created_users = {}
        admin_actor = None
        for username, email, full_name, role, cat, loc, rbac_roles in users_spec:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "email": email,
                    "full_name": full_name,
                    "role": role,
                    "account_category": cat,
                    "account_status": AccountStatus.ACTIVE,
                    "assigned_canteen_location": loc,
                    "is_staff": False,
                    "is_superuser": False,
                },
            )
            if created:
                user.set_password(password)
                user.save()
            created_users[username] = user
            if username == "main_admin":
                admin_actor = user

        for username, _, _, _, cat, loc, rbac_roles in users_spec:
            u = created_users[username]
            base_role = "STUDENT" if cat == AccountCategory.STUDENT else ("MAIN_ADMIN" if cat == AccountCategory.ADMINISTRATOR else "GENERAL_STAFF")
            assign_role_to_user(user=u, role_code=base_role, assigned_by=admin_actor)
            for rc in rbac_roles:
                assign_role_to_user(user=u, role_code=rc, assigned_by=admin_actor)
            if loc and "MINI_CANTEEN_OPERATOR" in rbac_roles:
                UserLocationAssignment.objects.get_or_create(
                    user=u,
                    location=loc,
                    is_active=True,
                    revoked_at__isnull=True,
                    defaults={"assigned_by": admin_actor},
                )
            sync_user_legacy_role_field(u)

        operator = created_users["canteen_admin"]

        categories_data = [
            ("Breakfast & Tiffin", "Freshly prepared South Indian breakfast items", 1),
            ("Meals & Rice Bowls", "Lunch combos, variety rice, and mini meals", 2),
            ("Snacks & Bakery", "Hot puffs, samosas, sandwiches, and quick bites", 3),
            ("Beverages & Juices", "Degree filter coffee, masala tea, and fresh coolers", 4),
            ("Desserts & Sweets", "Traditional Indian sweets and bakery treats", 5),
        ]
        cat_map = {}
        for name, desc, order_idx in categories_data:
            cat, _ = FoodCategory.objects.get_or_create(
                name=name,
                defaults={"description": desc, "display_order": order_idx, "is_active": True},
            )
            cat_map[name] = cat

        items_data = [
            # Breakfast & Tiffin
            ("Breakfast & Tiffin", "Idli Set (3 Pcs)", "Soft steamed idlis served with sambar and coconut chutney.", "30.00", [main_loc, mca_loc]),
            ("Breakfast & Tiffin", "Masala Dosa", "Crispy dosa with potato masala, sambar, and two chutneys.", "50.00", [main_loc]),
            ("Breakfast & Tiffin", "Ghee Roast", "Golden crispy ghee roast dosa with chutney & sambar.", "60.00", [main_loc]),
            ("Breakfast & Tiffin", "Poori Masala (3 Pcs)", "Fluffy wheat pooris served with potato masala.", "45.00", [main_loc, mca_loc]),
            ("Breakfast & Tiffin", "Ven Pongal & Vada", "Hot ghee pongal paired with crispy medu vada and sambar.", "45.00", [main_loc, mca_loc, snh_loc]),
            ("Breakfast & Tiffin", "Medu Vada (2 Pcs)", "Crispy urad dal vadas served with coconut chutney.", "25.00", [main_loc, mca_loc, snh_loc]),
            # Meals & Rice Bowls
            ("Meals & Rice Bowls", "Veg Meals Combo", "Steamed rice, sambar, rasam, poriyal, curd, and appalam.", "65.00", [main_loc, mca_loc, snh_loc]),
            ("Meals & Rice Bowls", "Sambar Rice", "Hot sambar rice served with potato fry.", "45.00", [main_loc, mca_loc, snh_loc]),
            ("Meals & Rice Bowls", "Curd Rice", "Creamy tempered curd rice with pickle.", "40.00", [main_loc, mca_loc, snh_loc]),
            ("Meals & Rice Bowls", "Veg Fried Rice", "Wok-tossed vegetable fried rice with chili sauce.", "65.00", [main_loc, mca_loc, snh_loc]),
            ("Meals & Rice Bowls", "Paneer Fried Rice", "Spiced paneer cubes tossed with aromatic fried rice.", "85.00", [main_loc, mca_loc]),
            ("Meals & Rice Bowls", "Veg Biryani with Raita", "Fragrant basmati vegetable biryani served with onion raita.", "80.00", [main_loc, mca_loc, snh_loc]),
            ("Meals & Rice Bowls", "Lemon Rice", "Zesty tempered lemon rice with roasted peanuts and pickle.", "40.00", [main_loc, snh_loc]),
            # Snacks & Bakery
            ("Snacks & Bakery", "Veg Puff", "Flaky baked puff stuffed with spiced vegetable masala.", "20.00", [main_loc, mca_loc, snh_loc]),
            ("Snacks & Bakery", "Paneer Puff", "Golden baked puff filled with spiced paneer.", "30.00", [main_loc, mca_loc, snh_loc]),
            ("Snacks & Bakery", "Samosa (2 Pcs)", "Crispy potato-peas samosas served with mint chutney.", "25.00", [main_loc, mca_loc, snh_loc]),
            ("Snacks & Bakery", "Grilled Veg Sandwich", "Toasted cheese and vegetable sandwich.", "45.00", [main_loc, mca_loc]),
            ("Snacks & Bakery", "Bread Omelette", "Spiced two-egg omelette toasted with buttered bread.", "40.00", [main_loc]),
            # Beverages & Juices
            ("Beverages & Juices", "Filter Coffee", "Authentic KEC degree filter coffee.", "20.00", [main_loc, mca_loc, snh_loc]),
            ("Beverages & Juices", "Masala Tea", "Hot cardamom & ginger spiced tea.", "15.00", [main_loc, mca_loc, snh_loc]),
            ("Beverages & Juices", "Fresh Lime Mint Cooler", "Chilled fresh lime juice with mint leaves.", "25.00", [main_loc, mca_loc, snh_loc]),
            ("Beverages & Juices", "Mango Lassi", "Thick chilled mango yogurt smoothie.", "40.00", [main_loc, mca_loc]),
            ("Beverages & Juices", "Rose Milk", "Chilled sweet rose-flavored milk.", "30.00", [main_loc, mca_loc, snh_loc]),
            # Desserts & Sweets
            ("Desserts & Sweets", "Gulab Jamun (2 Pcs)", "Warm cardamom-scented gulab jamuns in sugar syrup.", "30.00", [main_loc, mca_loc, snh_loc]),
            ("Desserts & Sweets", "Chocolate Brownie", "Rich baked dark chocolate fudge brownie.", "45.00", [main_loc, snh_loc]),
        ]

        for cat_name, item_name, desc, price, available_locs in items_data:
            item, _ = FoodItem.objects.get_or_create(
                category=cat_map[cat_name],
                name=item_name,
                defaults={
                    "description": desc,
                    "price": price,
                    "is_enabled": True,
                    "is_available": True,
                    "created_by": operator,
                },
            )
            for loc in [main_loc, mca_loc, snh_loc]:
                MenuAvailability.objects.get_or_create(
                    food_item=item,
                    location=loc,
                    defaults={
                        "is_available": loc in available_locs,
                        "updated_by": operator,
                    },
                )

        from datetime import date, time

        LostFoundItem.objects.get_or_create(
            title="Blue KEC ID Card Holder",
            defaults={
                "reporter": created_users["student1"],
                "item_type": LostFoundItem.ItemType.FOUND,
                "description": "Found near IT Park ground floor corridor.",
                "category": "ID / Documents",
                "location_detail": "IT Park Block",
                "reported_date": date.today(),
            },
        )
        CampusRoute.objects.get_or_create(
            route_code="KEC-R01",
            defaults={
                "route_name": "Erode Bus Stand – Perundurai – KEC Main Gate",
                "origin": "Erode Central Bus Stand",
                "destination": "KEC Main Gate",
                "stops": ["Erode Bus Stand (07:35)", "Thindal (07:50)", "Perundurai (08:15)", "KEC Main Gate (08:30)"],
                "departure_time": time(7, 35),
                "arrival_time": time(8, 30),
                "vehicle_number": "TN-33-KEC-101",
                "managed_by": created_users["lf_route_staff"],
            },
        )

        self.stdout.write(self.style.SUCCESS("Seeded CampusConnect demo accounts, RBAC roles, and modules."))
