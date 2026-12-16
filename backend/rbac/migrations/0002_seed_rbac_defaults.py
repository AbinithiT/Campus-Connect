"""Seed CampusConnect operational modules, roles, permissions, and role-permission mappings."""

from django.db import migrations


def seed_rbac_defaults(apps, schema_editor):
    Module = apps.get_model("rbac", "Module")
    Role = apps.get_model("rbac", "Role")
    Permission = apps.get_model("rbac", "Permission")
    RolePermission = apps.get_model("rbac", "RolePermission")

    modules_spec = {
        "LOST_FOUND": ("Lost & Found", "Campus lost and found reporting and item claim verification"),
        "CANTEEN": ("Canteen", "Main and mini-canteen menu, ordering, payments, dispatch, and collection"),
        "ROUTES": ("Route Management", "Campus transport routes, stops, and schedule management"),
    }
    mod_map = {}
    for code, (name, desc) in modules_spec.items():
        mod, _ = Module.objects.update_or_create(
            code=code,
            defaults={"name": name, "description": desc, "is_active": True},
        )
        mod_map[code] = mod

    roles_spec = [
        ("STUDENT", "Student", "Standard student account role across modules", None),
        ("GENERAL_STAFF", "General Staff", "Base staff role; operational roles must be explicitly assigned", None),
        ("MAIN_ADMIN", "Main Administrator", "Institutional administrator managing users, roles, and audit logs", None),
        ("LOST_FOUND_OFFICER", "Lost & Found Officer", "Operational moderation and claim approval for Lost & Found", "LOST_FOUND"),
        ("CANTEEN_OPERATOR", "Canteen Operator", "Main Canteen administration, menu, orders, dispatch, refunds", "CANTEEN"),
        ("MINI_CANTEEN_OPERATOR", "Mini-Canteen Operator", "Location-scoped mini-canteen receiving and pickup verification", "CANTEEN"),
        ("ROUTE_MANAGER", "Route Manager", "Operational management of campus routes and schedules", "ROUTES"),
    ]
    role_map = {}
    for code, name, desc, mod_code in roles_spec:
        role, _ = Role.objects.update_or_create(
            code=code,
            defaults={
                "name": name,
                "description": desc,
                "module": mod_map[mod_code] if mod_code else None,
                "is_system_role": True,
                "is_active": True,
            },
        )
        role_map[code] = role

    perms_spec = [
        # Lost & Found
        ("LOST_FOUND", "lost_found.view", "View Lost & Found reports"),
        ("LOST_FOUND", "lost_found.report", "Create Lost & Found report"),
        ("LOST_FOUND", "lost_found.claim", "Submit claim for found item"),
        ("LOST_FOUND", "lost_found.moderate", "Verify, resolve, and approve claims in Lost & Found"),
        # Canteen
        ("CANTEEN", "canteen.order", "Browse menu, manage cart, and place food orders"),
        ("CANTEEN", "canteen.menu.manage", "Manage food categories, items, and master availability"),
        ("CANTEEN", "canteen.location.availability", "Update location-specific menu availability"),
        ("CANTEEN", "canteen.orders.manage", "Manage canteen orders, dispatch, and refunds"),
        ("CANTEEN", "canteen.collection.verify", "Verify collection PINs and receive mini-canteen batches"),
        # Route Management
        ("ROUTES", "routes.view", "View campus transport routes and schedules"),
        ("ROUTES", "routes.manage", "Create, update, and manage campus routes"),
    ]
    perm_map = {}
    for mod_code, code, name in perms_spec:
        perm, _ = Permission.objects.update_or_create(
            code=code,
            defaults={"module": mod_map[mod_code], "name": name},
        )
        perm_map[code] = perm

    mapping = {
        "STUDENT": ["lost_found.view", "lost_found.report", "lost_found.claim", "canteen.order", "routes.view"],
        "GENERAL_STAFF": ["lost_found.view", "lost_found.report", "lost_found.claim", "canteen.order", "routes.view"],
        "MAIN_ADMIN": list(perm_map.keys()),
        "LOST_FOUND_OFFICER": ["lost_found.view", "lost_found.report", "lost_found.claim", "lost_found.moderate"],
        "CANTEEN_OPERATOR": [
            "canteen.menu.manage",
            "canteen.location.availability",
            "canteen.orders.manage",
            "canteen.collection.verify",
        ],
        "MINI_CANTEEN_OPERATOR": ["canteen.location.availability", "canteen.collection.verify"],
        "ROUTE_MANAGER": ["routes.view", "routes.manage"],
    }
    for role_code, perm_codes in mapping.items():
        for perm_code in perm_codes:
            RolePermission.objects.get_or_create(
                role=role_map[role_code],
                permission=perm_map[perm_code],
            )


def unseed_rbac_defaults(apps, schema_editor):
    RolePermission = apps.get_model("rbac", "RolePermission")
    RolePermission.objects.all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ("rbac", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_rbac_defaults, reverse_code=unseed_rbac_defaults),
    ]
