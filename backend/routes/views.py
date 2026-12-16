"""RBAC-enforced Campus Map, Classroom Navigation, and Route Management API views."""

from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.response import Response
from rest_framework.views import APIView

from rbac.permissions import IsActiveAuthenticated
from rbac.services import log_security_event
from routes.models import CampusPlace, CampusRoute
from routes.navigation import build_campus_navigation
from routes.serializers import CampusPlaceSerializer, CampusRouteSerializer


class CanViewRoutes(IsActiveAuthenticated):
    """Allow Students, General Staff, Route Managers, and Main Admin (deny canteen-only operators)."""

    message = "You are not authorized to access Campus Map & Route Management."

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        user = request.user
        if user.has_role("ROUTE_MANAGER") or user.is_main_admin:
            return True
        if user.is_any_canteen_operator:
            return False
        return user.has_any_role("STUDENT", "GENERAL_STAFF", "LOST_FOUND_OFFICER")


class IsRouteManager(IsActiveAuthenticated):
    """Operational route & campus map management strictly restricted to ROUTE_MANAGER (or MAIN_ADMIN)."""

    message = "Route Manager role is required to manage campus routes and map locations."

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        return request.user.has_role("ROUTE_MANAGER") or request.user.is_main_admin


class CampusRouteListCreateView(generics.ListCreateAPIView):
    serializer_class = CampusRouteSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsRouteManager()]
        return [CanViewRoutes()]

    def get_queryset(self):
        qs = CampusRoute.objects.select_related("managed_by").all()
        if not (self.request.user.has_role("ROUTE_MANAGER") or self.request.user.is_main_admin):
            qs = qs.filter(is_active=True)
        return qs

    def perform_create(self, serializer):
        route = serializer.save(managed_by=self.request.user)
        log_security_event(
            user=self.request.user,
            action="ROUTE_CREATED",
            object_type="CampusRoute",
            object_id=route.id,
            module_code="ROUTES",
            metadata={"route_code": route.route_code, "route_name": route.route_name},
            request=self.request,
        )


class CampusRouteDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = CampusRouteSerializer
    queryset = CampusRoute.objects.select_related("managed_by").all()

    def get_permissions(self):
        if self.request.method == "GET":
            return [CanViewRoutes()]
        return [IsRouteManager()]

    def perform_update(self, serializer):
        route = serializer.save()
        log_security_event(
            user=self.request.user,
            action="ROUTE_UPDATED",
            object_type="CampusRoute",
            object_id=route.id,
            module_code="ROUTES",
            metadata={"route_code": route.route_code, "is_active": route.is_active},
            request=self.request,
        )


class CampusPlaceListCreateView(generics.ListCreateAPIView):
    """List/search navigable campus blocks, classrooms, labs, and canteens."""

    serializer_class = CampusPlaceSerializer
    pagination_class = None

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsRouteManager()]
        return [CanViewRoutes()]

    def get_queryset(self):
        qs = CampusPlace.objects.all()
        if not (self.request.user.has_role("ROUTE_MANAGER") or self.request.user.is_main_admin):
            qs = qs.filter(is_active=True)
        q = self.request.query_params.get("search", "").strip()
        if q:
            qs = qs.filter(
                Q(name__icontains=q)
                | Q(place_code__icontains=q)
                | Q(block_name__icontains=q)
                | Q(room_number__icontains=q)
                | Q(landmark__icontains=q)
            )
        place_type = self.request.query_params.get("place_type", "").strip().upper()
        if place_type:
            qs = qs.filter(place_type=place_type)
        return qs

    def perform_create(self, serializer):
        place = serializer.save(managed_by=self.request.user)
        log_security_event(
            user=self.request.user,
            action="CAMPUS_PLACE_CREATED",
            object_type="CampusPlace",
            object_id=place.id,
            module_code="ROUTES",
            metadata={"place_code": place.place_code, "name": place.name},
            request=self.request,
        )


class CampusPlaceDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = CampusPlaceSerializer
    queryset = CampusPlace.objects.all()

    def get_permissions(self):
        if self.request.method == "GET":
            return [CanViewRoutes()]
        return [IsRouteManager()]


class CampusNavigateView(APIView):
    """Compute step-by-step campus, block, floor, and classroom directions between two places."""

    permission_classes = [CanViewRoutes]

    def get(self, request):
        from_id = request.query_params.get("from")
        to_id = request.query_params.get("to")
        destination = get_object_or_404(CampusPlace, id=to_id, is_active=True)

        origin = None
        if from_id:
            origin = CampusPlace.objects.filter(id=from_id, is_active=True).first()
        if origin is None:
            origin = CampusPlace.objects.filter(place_code="MAIN-GATE", is_active=True).first()

        nav_data = build_campus_navigation(origin, destination)

        return Response(
            {
                "origin": CampusPlaceSerializer(origin).data if origin else None,
                "destination": CampusPlaceSerializer(destination).data,
                **nav_data,
            }
        )
