"""Seed the three approved CampusConnect canteen collection locations."""

from datetime import time

from django.db import migrations


def seed_locations(apps, schema_editor):
    CanteenLocation = apps.get_model("canteen", "CanteenLocation")
    locations = [
        {
            "code": "MAIN",
            "name": "Main Canteen",
            "location_type": "MAIN",
            "order_cutoff_time": None,
            "scheduled_arrival_time": None,
            "is_active": True,
        },
        {
            "code": "MCA",
            "name": "MCA Mini-Canteen",
            "location_type": "MINI",
            "order_cutoff_time": time(11, 30, 0),
            "scheduled_arrival_time": time(12, 30, 0),
            "is_active": True,
        },
        {
            "code": "SNH",
            "name": "SNH Mini-Canteen",
            "location_type": "MINI",
            "order_cutoff_time": time(11, 30, 0),
            "scheduled_arrival_time": time(12, 30, 0),
            "is_active": True,
        },
    ]
    for loc in locations:
        CanteenLocation.objects.update_or_create(
            code=loc["code"],
            defaults=loc,
        )


def unseed_locations(apps, schema_editor):
    CanteenLocation = apps.get_model("canteen", "CanteenLocation")
    CanteenLocation.objects.filter(code__in=["MAIN", "MCA", "SNH"]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("canteen", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_locations, reverse_code=unseed_locations),
    ]
