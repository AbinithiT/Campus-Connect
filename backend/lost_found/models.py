"""Lost & Found module models."""

from django.conf import settings
from django.db import models


class LostFoundItem(models.Model):
    class ItemType(models.TextChoices):
        LOST = "LOST", "Lost"
        FOUND = "FOUND", "Found"

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        CLAIM_PENDING = "CLAIM_PENDING", "Claim Pending"
        RESOLVED = "RESOLVED", "Resolved"
        CLOSED = "CLOSED", "Closed"

    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="lost_found_reports",
    )
    item_type = models.CharField(max_length=16, choices=ItemType.choices, db_index=True)
    title = models.CharField(max_length=150)
    description = models.TextField()
    category = models.CharField(max_length=80, default="General")
    location_detail = models.CharField(max_length=150)
    reported_date = models.DateField()
    image = models.ImageField(upload_to="lost_found/items/", null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN,
        db_index=True,
    )
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="verified_lost_found_items",
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "lost_found_items"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"[{self.item_type}] {self.title} ({self.status})"


class LostFoundClaim(models.Model):
    class ClaimStatus(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    item = models.ForeignKey(
        LostFoundItem,
        on_delete=models.CASCADE,
        related_name="claims",
    )
    claimant = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="lost_found_claims",
    )
    proof_description = models.TextField()
    status = models.CharField(
        max_length=16,
        choices=ClaimStatus.choices,
        default=ClaimStatus.PENDING,
        db_index=True,
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reviewed_lost_found_claims",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "lost_found_claims"
        ordering = ["-created_at"]
