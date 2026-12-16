"""RBAC-enforced Lost & Found API views."""

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from lost_found.models import LostFoundClaim, LostFoundItem
from lost_found.serializers import LostFoundClaimSerializer, LostFoundItemSerializer
from rbac.permissions import IsActiveAuthenticated
from rbac.services import log_security_event


class CanAccessLostFoundUser(IsActiveAuthenticated):
    """Allow Students, General Staff, Lost & Found Officers, and Main Admin (deny canteen-only operators)."""

    message = "You are not authorized to access the Lost & Found module."

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        user = request.user
        if user.has_role("LOST_FOUND_OFFICER") or user.is_main_admin:
            return True
        if user.is_any_canteen_operator:
            return False
        return user.has_any_role("STUDENT", "GENERAL_STAFF", "ROUTE_MANAGER")


class IsLostFoundOfficer(IsActiveAuthenticated):
    """Operational moderation restricted strictly to LOST_FOUND_OFFICER (or MAIN_ADMIN)."""

    message = "Lost & Found Officer role is required for this operational action."

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        return request.user.has_role("LOST_FOUND_OFFICER") or request.user.is_main_admin


class LostFoundItemListCreateView(generics.ListCreateAPIView):
    serializer_class = LostFoundItemSerializer
    permission_classes = [CanAccessLostFoundUser]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_queryset(self):
        qs = LostFoundItem.objects.select_related("reporter", "verified_by").prefetch_related("claims__claimant")
        item_type = self.request.query_params.get("item_type")
        if item_type:
            qs = qs.filter(item_type=item_type.upper())
        search = self.request.query_params.get("search")
        if search:
            qs = qs.filter(title__icontains=search.strip())
        return qs

    def perform_create(self, serializer):
        item = serializer.save(reporter=self.request.user)
        log_security_event(
            user=self.request.user,
            action="LOST_FOUND_REPORT_CREATED",
            object_type="LostFoundItem",
            object_id=item.id,
            module_code="LOST_FOUND",
            metadata={"title": item.title, "item_type": item.item_type},
            request=self.request,
        )


class LostFoundItemModerateView(APIView):
    """Operational endpoint: Lost & Found Officer verifies/resolves/closes reports."""

    permission_classes = [IsLostFoundOfficer]

    def patch(self, request, pk: int):
        item = get_object_or_404(LostFoundItem, id=pk)
        new_status = str(request.data.get("status", "")).upper()
        if new_status not in {
            LostFoundItem.Status.OPEN,
            LostFoundItem.Status.CLAIM_PENDING,
            LostFoundItem.Status.RESOLVED,
            LostFoundItem.Status.CLOSED,
        }:
            raise ValidationError({"status": "Invalid Lost & Found status."})

        item.status = new_status
        item.verified_by = request.user
        item.verified_at = timezone.now()
        item.save(update_fields=["status", "verified_by", "verified_at", "updated_at"])

        log_security_event(
            user=request.user,
            action="LOST_FOUND_ITEM_MODERATED",
            object_type="LostFoundItem",
            object_id=item.id,
            module_code="LOST_FOUND",
            metadata={"new_status": new_status},
            request=request,
        )
        return Response(LostFoundItemSerializer(item).data)


class LostFoundClaimCreateView(APIView):
    """Submit a claim for an open Lost & Found item."""

    permission_classes = [CanAccessLostFoundUser]

    def post(self, request, pk: int):
        item = get_object_or_404(LostFoundItem, id=pk)
        if item.reporter_id == request.user.id:
            raise ValidationError({"item": "You cannot submit a claim on your own report."})
        if item.status in {LostFoundItem.Status.RESOLVED, LostFoundItem.Status.CLOSED}:
            raise ValidationError({"item": "This item has already been resolved or closed."})

        serializer = LostFoundClaimSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        claim = serializer.save(item=item, claimant=request.user)
        if item.status == LostFoundItem.Status.OPEN:
            item.status = LostFoundItem.Status.CLAIM_PENDING
            item.save(update_fields=["status", "updated_at"])

        log_security_event(
            user=request.user,
            action="LOST_FOUND_CLAIM_SUBMITTED",
            object_type="LostFoundClaim",
            object_id=claim.id,
            module_code="LOST_FOUND",
            metadata={"item_id": item.id},
            request=request,
        )
        return Response(LostFoundClaimSerializer(claim).data, status=status.HTTP_201_CREATED)


class LostFoundClaimListView(generics.ListAPIView):
    """Operational list of all claims for Lost & Found Officers."""

    serializer_class = LostFoundClaimSerializer
    permission_classes = [IsLostFoundOfficer]
    queryset = LostFoundClaim.objects.select_related("item", "claimant").all()


class LostFoundClaimReviewView(APIView):
    """Operational endpoint: Lost & Found Officer approves or rejects a claim."""

    permission_classes = [IsLostFoundOfficer]

    @transaction.atomic
    def post(self, request, pk: int):
        claim = get_object_or_404(LostFoundClaim.objects.select_for_update().select_related("item"), id=pk)
        if claim.claimant_id == request.user.id:
            raise PermissionDenied("Officers cannot approve their own claims.")
        if claim.status != LostFoundClaim.ClaimStatus.PENDING:
            raise ValidationError({"status": "Claim has already been reviewed."})

        decision = str(request.data.get("decision", "")).upper()
        if decision not in ("APPROVE", "REJECT"):
            raise ValidationError({"decision": "Decision must be APPROVE or REJECT."})

        claim.status = (
            LostFoundClaim.ClaimStatus.APPROVED
            if decision == "APPROVE"
            else LostFoundClaim.ClaimStatus.REJECTED
        )
        claim.reviewed_by = request.user
        claim.reviewed_at = timezone.now()
        claim.remarks = str(request.data.get("remarks", ""))
        claim.save(update_fields=["status", "reviewed_by", "reviewed_at", "remarks"])

        if decision == "APPROVE":
            claim.item.status = LostFoundItem.Status.RESOLVED
            claim.item.verified_by = request.user
            claim.item.verified_at = timezone.now()
            claim.item.save(update_fields=["status", "verified_by", "verified_at", "updated_at"])

        log_security_event(
            user=request.user,
            action="LOST_FOUND_CLAIM_REVIEWED",
            object_type="LostFoundClaim",
            object_id=claim.id,
            module_code="LOST_FOUND",
            metadata={"decision": decision, "item_id": claim.item_id},
            request=request,
        )
        return Response(LostFoundClaimSerializer(claim).data)
