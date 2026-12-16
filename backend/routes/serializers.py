"""Serializers for Campus Map, Classroom Navigation, and Route Management."""

from rest_framework import serializers

from routes.models import CampusPlace, CampusRoute


class CampusRouteSerializer(serializers.ModelSerializer):
    managed_by_email = serializers.CharField(source="managed_by.email", read_only=True)

    class Meta:
        model = CampusRoute
        fields = [
            "id",
            "route_code",
            "route_name",
            "origin",
            "destination",
            "stops",
            "departure_time",
            "arrival_time",
            "vehicle_number",
            "is_active",
            "managed_by",
            "managed_by_email",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "managed_by", "managed_by_email", "created_at", "updated_at"]


class CampusPlaceSerializer(serializers.ModelSerializer):
    place_type_display = serializers.CharField(source="get_place_type_display", read_only=True)

    class Meta:
        model = CampusPlace
        fields = [
            "id",
            "place_code",
            "name",
            "place_type",
            "place_type_display",
            "block_name",
            "floor",
            "room_number",
            "landmark",
            "directions_steps",
            "map_x",
            "map_y",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "place_type_display", "created_at", "updated_at"]
