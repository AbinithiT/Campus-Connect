from django.urls import path

from accounts.views import (
    AccountActivateView,
    CSRFTokenView,
    CampusLoginView,
    CampusSignupView,
    CanteenPortalLoginView,
    CurrentUserView,
    LogoutView,
    StaffSelfRegisterView,
)

urlpatterns = [
    path("csrf/", CSRFTokenView.as_view(), name="auth-csrf"),
    path("signup/", CampusSignupView.as_view(), name="auth-signup"),
    path("staff-register/", StaffSelfRegisterView.as_view(), name="auth-staff-register"),
    path("activate/", AccountActivateView.as_view(), name="auth-activate"),
    path("login/", CampusLoginView.as_view(), name="auth-login"),
    path("canteen-login/", CanteenPortalLoginView.as_view(), name="auth-canteen-login"),
    path("logout/", LogoutView.as_view(), name="auth-logout"),
    path("me/", CurrentUserView.as_view(), name="auth-me"),
]
