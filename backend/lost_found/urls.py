from django.urls import path

from lost_found.views import (
    LostFoundClaimCreateView,
    LostFoundClaimListView,
    LostFoundClaimReviewView,
    LostFoundItemListCreateView,
    LostFoundItemModerateView,
)

urlpatterns = [
    path("items/", LostFoundItemListCreateView.as_view(), name="lost-found-items"),
    path("items/<int:pk>/moderate/", LostFoundItemModerateView.as_view(), name="lost-found-moderate"),
    path("items/<int:pk>/claim/", LostFoundClaimCreateView.as_view(), name="lost-found-claim"),
    path("claims/", LostFoundClaimListView.as_view(), name="lost-found-claims"),
    path("claims/<int:pk>/review/", LostFoundClaimReviewView.as_view(), name="lost-found-claim-review"),
]
