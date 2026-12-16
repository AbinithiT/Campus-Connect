"""Serializers for the CampusConnect Lost & Found module."""

import os

from rest_framework import serializers

from lost_found.models import LostFoundClaim, LostFoundItem


class LostFoundClaimSerializer(serializers.ModelSerializer):
    claimant_email = serializers.CharField(source="claimant.email", read_only=True)
    claimant_name = serializers.CharField(source="claimant.full_name", read_only=True)
    item_title = serializers.CharField(source="item.title", read_only=True)

    class Meta:
        model = LostFoundClaim
        fields = [
            "id",
            "item",
            "item_title",
            "claimant",
            "claimant_email",
            "claimant_name",
            "proof_description",
            "status",
            "reviewed_by",
            "reviewed_at",
            "remarks",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "item",
            "item_title",
            "claimant",
            "claimant_email",
            "claimant_name",
            "status",
            "reviewed_by",
            "reviewed_at",
            "remarks",
            "created_at",
        ]


class LostFoundItemSerializer(serializers.ModelSerializer):
    reporter_email = serializers.CharField(source="reporter.email", read_only=True)
    reporter_name = serializers.CharField(source="reporter.full_name", read_only=True)
    claims = LostFoundClaimSerializer(many=True, read_only=True)

    class Meta:
        model = LostFoundItem
        fields = [
            "id",
            "reporter",
            "reporter_email",
            "reporter_name",
            "item_type",
            "title",
            "description",
            "category",
            "location_detail",
            "reported_date",
            "image",
            "status",
            "verified_by",
            "verified_at",
            "claims",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "reporter",
            "reporter_email",
            "reporter_name",
            "status",
            "verified_by",
            "verified_at",
            "claims",
            "created_at",
            "updated_at",
        ]

    def validate_image(self, image):
        if image is None:
            return image
        ext = os.path.splitext(image.name)[1].lower()
        if ext not in {".jpg", ".jpeg", ".png", ".webp"}:
            raise serializers.ValidationError("Only JPG, PNG, and WEBP images are allowed.")
        if image.size > 5 * 1024 * 1024:
            raise serializers.ValidationError("Image size must not exceed 5 MB.")
        return image
