"""Campus Map, Classroom Wayfinding, and Route Management models."""

from django.conf import settings
from django.db import models


class CampusRoute(models.Model):
    route_code = models.CharField(max_length=32, unique=True)
    route_name = models.CharField(max_length=150)
    origin = models.CharField(max_length=120)
    destination = models.CharField(max_length=120)
    stops = models.JSONField(default=list, blank=True)
    departure_time = models.TimeField()
    arrival_time = models.TimeField()
    vehicle_number = models.CharField(max_length=40, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    managed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="managed_routes",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "campus_routes"
        ordering = ["route_code"]

    def __str__(self) -> str:
        return f"{self.route_code}: {self.route_name}"


class CampusPlace(models.Model):
    """Navigable campus buildings, classrooms, labs, canteens, and landmarks inside KEC."""

    class PlaceType(models.TextChoices):
        GATE = "GATE", "Campus Gate"
        BLOCK = "BLOCK", "Academic Block"
        CLASSROOM = "CLASSROOM", "Classroom"
        LAB = "LAB", "Laboratory"
        CANTEEN = "CANTEEN", "Canteen"
        FACILITY = "FACILITY", "Campus Facility"

    place_code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=150)
    place_type = models.CharField(max_length=20, choices=PlaceType.choices, db_index=True)
    block_name = models.CharField(max_length=120, db_index=True)
    floor = models.CharField(max_length=60, default="Ground Floor")
    room_number = models.CharField(max_length=40, blank=True)
    landmark = models.CharField(max_length=160, blank=True)
    directions_steps = models.JSONField(
        default=list,
        blank=True,
        help_text="Step-by-step walking directions from Main Gate / block entrance to this place.",
    )
    map_x = models.FloatField(default=50.0, help_text="X percentage (0-100) on campus map.")
    map_y = models.FloatField(default=50.0, help_text="Y percentage (0-100) on campus map.")
    is_active = models.BooleanField(default=True, db_index=True)
    managed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="managed_campus_places",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "campus_places"
        ordering = ["block_name", "floor", "name"]

    def __str__(self) -> str:
        return f"{self.place_code} — {self.name}"
