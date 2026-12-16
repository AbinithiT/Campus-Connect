from django.urls import path

from routes.views import (
    CampusNavigateView,
    CampusPlaceDetailView,
    CampusPlaceListCreateView,
    CampusRouteDetailView,
    CampusRouteListCreateView,
)

urlpatterns = [
    path("", CampusRouteListCreateView.as_view(), name="routes-list"),
    path("places/", CampusPlaceListCreateView.as_view(), name="routes-places"),
    path("places/<int:pk>/", CampusPlaceDetailView.as_view(), name="routes-place-detail"),
    path("navigate/", CampusNavigateView.as_view(), name="routes-navigate"),
    path("<int:pk>/", CampusRouteDetailView.as_view(), name="routes-detail"),
]
